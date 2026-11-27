"""Servicios de visualización e integración para CineConecta (RF-VIS01, RF-VIS02, RNF06)."""

import uuid
from datetime import datetime, timedelta, timezone as dt_timezone
from django.conf import settings
from django.db import connection
from django.utils import timezone
from pymongo.errors import DuplicateKeyError

from cineconecta.mongo import db


class ViewingError(Exception):
    """Excepción base para errores de visualización."""


class ReferenciaInvalida(ViewingError):
    """RNF06: Una referencia entre bases (perfil en PostgreSQL o contenido en MongoDB) no existe."""


class AutorizacionDenegada(ViewingError):
    """RF-VIS03: La reproducción fue denegada por no cumplir alguna regla de negocio.

    Motivos válidos (Enum):
      - SUSCRIPCION_VENCIDA
      - PERFIL_INACTIVO
      - CONTENIDO_NO_DISPONIBLE
      - CLASIFICACION_NO_PERMITIDA
    """

    def __init__(self, motivo, detalle=""):
        self.motivo = motivo
        self.detalle = detalle
        super().__init__(detalle or motivo)


class SerieSinEpisodio(ViewingError):
    """RF-VIS04: Se intentó reproducir una serie sin especificar el identificador de episodio."""


class TransicionInvalida(ViewingError):
    """RF-VIS05: Se intentó una transición inválida de estado en la reproducción (HTTP 409)."""


class ContenidoRetirado(ViewingError):
    """RF-VIS11: Se intentó reproducir un contenido retirado del catálogo (HTTP 409)."""


class ContenidoDuplicado(ViewingError):
    """RF-VIS01: El contenido ya existe en Mi lista para ese perfil."""


class PerfilNoAutorizado(ViewingError):
    """RNF03: El perfil no pertenece a la cuenta autenticada o no está activo."""


def asegurar_indices():
    """Asegura los índices de MongoDB según docs/modelo-de-datos.md."""
    # my_list: único (profileId, contentId)
    db.my_list.create_index([("profileId", 1), ("contentId", 1)], unique=True)
    # viewing_sessions: para informe de consumo y para historial de perfil
    db.viewing_sessions.create_index([("startedAt", 1), ("planIdAtStart", 1), ("contentType", 1)])
    db.viewing_sessions.create_index([("profileId", 1), ("startedAt", -1)])
    # viewing_progress: único por pieza y compuesto para Continuar viendo
    db.viewing_progress.create_index([("profileId", 1), ("contentId", 1), ("episodeId", 1)], unique=True)
    db.viewing_progress.create_index([("profileId", 1), ("completed", 1), ("lastActivityAt", -1)])


def verificar_perfil(profile_id, account_id=None):
    """Verifica que el perfil exista en PostgreSQL y pertenezca a la cuenta si se indica."""
    with connection.cursor() as cur:
        cur.execute(
            "SELECT profileId, accountId, name, isActive, maxAgeRating FROM profiles WHERE profileId = %s",
            [profile_id],
        )
        row = cur.fetchone()

    if not row:
        raise ReferenciaInvalida(f"El perfil {profile_id} no existe.")

    if account_id is not None and row[1] != account_id:
        raise PerfilNoAutorizado("El perfil no pertenece a la cuenta autenticada.")

    return {
        "id": row[0],
        "account_id": row[1],
        "name": row[2],
        "is_active": row[3] == "1",
        "max_age_rating": row[4],
    }


def verificar_contenido(content_id):
    """Verifica que el contenido exista en la colección contents de MongoDB."""
    contenido = db.contents.find_one({"_id": str(content_id)})
    if not contenido:
        raise ReferenciaInvalida(f"El contenido {content_id} no existe.")
    return contenido


def listar_perfiles_activos(account_id):
    """Lista perfiles activos de la cuenta para navegación en la interfaz."""
    with connection.cursor() as cur:
        cur.execute(
            "SELECT profileId, name, maxAgeRating FROM profiles WHERE accountId = %s AND isActive = '1' ORDER BY profileId",
            [account_id],
        )
        return [{"id": r[0], "name": r[1], "max_age_rating": r[2]} for r in cur.fetchall()]


def agregar_a_mi_lista(profile_id, content_id, account_id=None):
    """Agrega un contenido a Mi lista verificando referencias (RNF06) y duplicados (RF-VIS01).

    Lanza ReferenciaInvalida (HTTP 422), ContenidoDuplicado (HTTP 409) o PerfilNoAutorizado (HTTP 403).
    """
    asegurar_indices()
    # RNF06: Validar en PostgreSQL y en MongoDB antes de escribir
    perfil = verificar_perfil(profile_id, account_id)
    contenido = verificar_contenido(content_id)
    # Un perfil no guarda lo que su clasificación no le deja ver (misma regla que RF-VIS03).
    if contenido.get("ageRating", 0) > perfil["max_age_rating"]:
        raise AutorizacionDenegada(
            "CLASIFICACION_NO_PERMITIDA",
            f"«{contenido.get('title')}» es para mayores de {contenido.get('ageRating')} años y el perfil "
            f"'{perfil['name']}' solo permite hasta {perfil['max_age_rating']}+.",
        )

    # RF-VIS01: Comprobar duplicado
    if db.my_list.find_one({"profileId": profile_id, "contentId": str(content_id)}):
        raise ContenidoDuplicado("El contenido ya está en Mi lista.")

    try:
        doc = {
            "profileId": int(profile_id),
            "contentId": str(content_id),
            "addedAt": timezone.now(),
        }
        db.my_list.insert_one(doc)
        return doc
    except DuplicateKeyError as e:
        raise ContenidoDuplicado("El contenido ya está en Mi lista.") from e


def retirar_de_mi_lista(profile_id, content_id, account_id=None):
    """Retira un contenido de Mi lista (RF-VIS01)."""
    verificar_perfil(profile_id, account_id)
    res = db.my_list.delete_one({"profileId": int(profile_id), "contentId": str(content_id)})
    return res.deleted_count > 0


def obtener_mi_lista(profile_id, account_id=None):
    """Consulta Mi lista combinando con contents (RF-VIS02, docs/modelo-de-datos.md).

    Los contenidos con status RETIRED o no publicados se distinguen como disponible=False.
    """
    asegurar_indices()
    perfil = verificar_perfil(profile_id, account_id)

    pipeline = [
        {"$match": {"profileId": int(profile_id)}},
        {"$sort": {"addedAt": -1}},
        {
            "$lookup": {
                "from": "contents",
                "localField": "contentId",
                "foreignField": "_id",
                "as": "content",
            }
        },
    ]

    items = []
    for doc in db.my_list.aggregate(pipeline):
        content_arr = doc.get("content") or []
        content_info = content_arr[0] if content_arr else None

        if content_info:
            title = content_info.get("title", "Sin título")
            status = content_info.get("status", "UNKNOWN")
            cover_url = content_info.get("coverUrl", "")
            content_type = content_info.get("type", "")
            age_rating = content_info.get("ageRating", 0)
        else:
            title = "Contenido no disponible"
            status = "RETIRED"
            cover_url = ""
            content_type = ""
            age_rating = 0

        disponible = (status == "PUBLISHED")

        items.append({
            "content_id": doc["contentId"],
            "title": title,
            "added_at": doc.get("addedAt"),
            "disponible": disponible,
            "status": status,
            "cover_url": cover_url,
            "type": content_type,
            "age_rating": age_rating,
            # Guardado antes de esta regla o con la clasificación cambiada después: se muestra, no se reproduce.
            "permitido": age_rating <= perfil["max_age_rating"],
        })

    return items


def obtener_suscripcion_vigente(account_id):
    """Obtiene la suscripción vigente de una cuenta en PostgreSQL, o None."""
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT s.subscriptionId, s.planId, p.name, s.startsAt, s.endsAt
            FROM subscriptions s
            JOIN plans p ON p.planId = s.planId
            WHERE s.accountId = %s
              AND s.startsAt <= LOCALTIMESTAMP
              AND LOCALTIMESTAMP < s.endsAt
            ORDER BY s.endsAt DESC
            LIMIT 1
            """,
            [account_id],
        )
        row = cur.fetchone()
    if not row:
        return None
    return {
        "subscription_id": row[0],
        "plan_id": row[1],
        "plan_name": row[2],
        "starts_at": row[3],
        "ends_at": row[4],
    }


def verificar_autorizacion_reproduccion(account_id, profile_id, content_id, episode_id=None):
    """Verifica todas las condiciones de autorización antes de reproducir (RF-VIS03, RF-VIS04, RNF06).

    Reglas verificadas:
      1. RNF06 / RNF03: Perfil existente en PostgreSQL y perteneciente a la cuenta.
      2. RF-VIS03: Perfil activo (isActive = '1'). Motivo: PERFIL_INACTIVO.
      3. RF-VIS03: Suscripción vigente en PostgreSQL. Motivo: SUSCRIPCION_VENCIDA.
      4. RNF06: Contenido existente en MongoDB.
      5. RF-VIS03: Contenido publicado (status = 'PUBLISHED'). Motivo: CONTENIDO_NO_DISPONIBLE.
      6. RF-VIS03: ageRating <= maxAgeRating del perfil. Motivo: CLASIFICACION_NO_PERMITIDA.
      7. RF-VIS04 / RNF06: Si es SERIES, episode_id es obligatorio y debe existir en la serie.

    Devuelve un diccionario con los datos validados para la reproducción o lanza:
      - AutorizacionDenegada (HTTP 403)
      - SerieSinEpisodio (HTTP 400)
      - ReferenciaInvalida (HTTP 422)
      - PerfilNoAutorizado (HTTP 403)
    """
    # 1. Validar existencia del perfil en PostgreSQL (RNF06)
    with connection.cursor() as cur:
        cur.execute(
            "SELECT profileId, accountId, name, isActive, maxAgeRating FROM profiles WHERE profileId = %s",
            [profile_id],
        )
        perfil_row = cur.fetchone()

    if not perfil_row:
        raise ReferenciaInvalida(f"El perfil {profile_id} no existe.")

    pid, pacct, pname, pis_active, pmax_age = perfil_row
    if account_id is not None and pacct != account_id:
        raise PerfilNoAutorizado("El perfil no pertenece a la cuenta autenticada.")

    # 2. Validar perfil activo (RF-VIS03)
    if pis_active != "1":
        raise AutorizacionDenegada(
            "PERFIL_INACTIVO",
            f"El perfil '{pname}' se encuentra inactivo y no puede reproducir contenidos.",
        )

    # 3. Validar suscripción vigente en PostgreSQL (RF-VIS03)
    subs = obtener_suscripcion_vigente(pacct)
    if not subs:
        raise AutorizacionDenegada(
            "SUSCRIPCION_VENCIDA",
            "La cuenta no tiene una suscripción vigente. Debe contratar o renovar su plan para reproducir.",
        )

    # 4. Validar existencia de contenido en MongoDB (RNF06)
    contenido = db.contents.find_one({"_id": str(content_id)})
    if not contenido:
        raise ReferenciaInvalida(f"El contenido {content_id} no existe.")

    # 5. Validar estado de publicación (RF-VIS03)
    status = contenido.get("status")
    if status != "PUBLISHED":
        raise AutorizacionDenegada(
            "CONTENIDO_NO_DISPONIBLE",
            f"El contenido '{contenido.get('title')}' no está disponible (estado: {status}).",
        )

    # 6. Validar clasificación por edad (RF-VIS03)
    age_rating = int(contenido.get("ageRating", 0))
    if age_rating > pmax_age:
        raise AutorizacionDenegada(
            "CLASIFICACION_NO_PERMITIDA",
            f"La clasificación del contenido ({age_rating}+) supera el límite permitido para el perfil '{pname}' ({pmax_age}+).",
        )

    # 7. Validar series por episodio (RF-VIS04, RNF06)
    content_type = contenido.get("type")
    titulo_reproduccion = contenido.get("title", "Sin título")
    duracion_minutos = contenido.get("durationMinutes", 0)
    episodio_validado = None

    if content_type == "SERIES":
        if not episode_id:
            raise SerieSinEpisodio("Debe especificar un episodio para reproducir una serie.")

        found_ep = None
        for season in contenido.get("seasons", []):
            for ep in season.get("episodes", []):
                if ep.get("episodeId") == str(episode_id):
                    found_ep = ep
                    break
            if found_ep:
                break

        if not found_ep:
            raise ReferenciaInvalida(f"El episodio {episode_id} no existe en la serie '{titulo_reproduccion}'.")

        episodio_validado = str(episode_id)
        duracion_minutos = found_ep.get("durationMinutes", 0)
        titulo_reproduccion = f"{titulo_reproduccion}: {found_ep.get('title', '')}"

    return {
        "autorizado": True,
        "account_id": pacct,
        "profile_id": pid,
        "profile_name": pname,
        "content_id": str(content_id),
        "episode_id": episodio_validado,
        "content_type": content_type,
        "title": titulo_reproduccion,
        "duration_minutes": duracion_minutos,
        "subscription_id": subs["subscription_id"],
        "plan_id": subs["plan_id"],
        "plan_name": subs["plan_name"],
    }


def iniciar_sesion_reproduccion(account_id, profile_id, content_id, episode_id=None):
    """Inicia una nueva sesión de reproducción simulada (RF-VIS05, RF-VIS06, RF-VIS10).

    Verifica autorización multibase (RF-VIS03, RF-VIS04, RNF06). Si es denegada, no crea nada.
    RF-VIS11: Si el contenido está RETIRED, devuelve HTTP 409 (Contenido retirado).
    Si se autoriza, genera un nuevo documento inmutable en viewing_sessions y actualiza viewing_progress.
    """
    asegurar_indices()

    # RF-VIS11: Rechazo específico HTTP 409 para contenidos retirados al intentar reproducir
    cont_check = db.contents.find_one({"_id": str(content_id)})
    if cont_check and cont_check.get("status") == "RETIRED":
        raise ContenidoRetirado("Contenido retirado")

    # Integración obligatoria con autorización multibase
    auth = verificar_autorizacion_reproduccion(account_id, profile_id, content_id, episode_id)

    session_id = str(uuid.uuid4())
    ahora = timezone.now()
    duracion_segundos = auth["duration_minutes"] * 60

    # Revisar si existía progreso previo no completado para reanudar desde esa posición
    progreso_previo = db.viewing_progress.find_one({
        "profileId": auth["profile_id"],
        "contentId": auth["content_id"],
        "episodeId": auth["episode_id"],
    })
    posicion_inicial = 0
    if progreso_previo and not progreso_previo.get("completed", False):
        posicion_inicial = progreso_previo.get("lastPositionSeconds", 0)

    # Documento de sesión histórica (RF-VIS06)
    doc_sesion = {
        "_id": session_id,
        "profileId": auth["profile_id"],
        "accountId": auth["account_id"],
        "contentId": auth["content_id"],
        "episodeId": auth["episode_id"],
        "contentType": auth["content_type"],
        "subscriptionIdAtStart": auth["subscription_id"],
        "planIdAtStart": auth["plan_id"],
        "startedAt": ahora,
        "endedAt": None,
        "state": "PLAYING",
        "lastEventAt": ahora,
        "watchedSeconds": 0,
        "lastPositionSeconds": posicion_inicial,
        "durationSeconds": duracion_segundos,
        "completed": False,
    }
    db.viewing_sessions.insert_one(doc_sesion)

    # Actualizar estado actual en viewing_progress (RF-VIS10)
    db.viewing_progress.update_one(
        {
            "profileId": auth["profile_id"],
            "contentId": auth["content_id"],
            "episodeId": auth["episode_id"],
        },
        {
            "$set": {
                "profileId": auth["profile_id"],
                "contentId": auth["content_id"],
                "episodeId": auth["episode_id"],
                "contentType": auth["content_type"],
                "lastPositionSeconds": posicion_inicial,
                "durationSeconds": duracion_segundos,
                "completed": False,
                "completedAt": None,
                "lastActivityAt": ahora,
                "lastSessionId": session_id,
            }
        },
        upsert=True,
    )

    doc_sesion["title"] = auth["title"]
    doc_sesion["id"] = session_id
    return doc_sesion


def procesar_control_reproduccion(account_id, session_id, control, seek_seconds=None, simulated_seconds=None):
    """Procesa un control de reproducción (START, PAUSE, SEEK, END) sobre una sesión activa.

    Calcula watchedSeconds excluyendo saltos SEEK (RF-VIS07).
    Detecta completado al 90 % o con END (RF-VIS09).
    Lanza TransicionInvalida (HTTP 409) ante transiciones incorrectas o sesiones finalizadas.
    """
    asegurar_indices()
    sesion = db.viewing_sessions.find_one({"_id": str(session_id)})
    if not sesion:
        raise ReferenciaInvalida(f"La sesión {session_id} no existe.")

    if account_id is not None and sesion.get("accountId") != account_id:
        raise PerfilNoAutorizado("La sesión no pertenece a la cuenta autenticada.")

    # RF-VIS05: Prohibido modificar sesiones finalizadas
    if sesion.get("state") == "ENDED":
        raise TransicionInvalida("La sesión ya ha finalizado y no admite más controles.")

    ahora = timezone.now()
    estado_anterior = sesion.get("state")
    ultimo_evento = sesion.get("lastEventAt") or sesion.get("startedAt") or ahora
    if ultimo_evento and getattr(ultimo_evento, "tzinfo", None) is None:
        ultimo_evento = ultimo_evento.replace(tzinfo=dt_timezone.utc)

    # Segundos reales transcurridos desde el último evento
    if simulated_seconds is not None:
        segundos_reproducidos = max(0, int(simulated_seconds))
    else:
        segundos_reproducidos = max(0, int((ahora - ultimo_evento).total_seconds()))

    control_up = str(control).strip().upper()
    duracion = sesion.get("durationSeconds", 0)

    if control_up == "START":
        if estado_anterior == "PLAYING":
            raise TransicionInvalida("La reproducción ya se encuentra en curso.")
        nuevo_estado = "PLAYING"
        # De PAUSED a PLAYING no se suma tiempo mientras estuvo pausado
    elif control_up == "PAUSE":
        if estado_anterior == "PAUSED":
            raise TransicionInvalida("La reproducción ya se encuentra pausada.")
        nuevo_estado = "PAUSED"
        # Estaba en PLAYING: acumula tiempo reproducido real y avanza posición
        sesion["watchedSeconds"] = sesion.get("watchedSeconds", 0) + segundos_reproducidos
        sesion["lastPositionSeconds"] = sesion.get("lastPositionSeconds", 0) + segundos_reproducidos
    elif control_up == "SEEK":
        if seek_seconds is None:
            raise TransicionInvalida("Indique el segundo al que quiere saltar.")
        try:
            seek_val = int(seek_seconds)
        except (TypeError, ValueError):
            raise TransicionInvalida("El segundo al que quiere saltar debe ser un número entero mayor que 0.")
        if seek_val <= 0:
            raise TransicionInvalida("El segundo al que quiere saltar debe ser mayor que 0.")
        if seek_val > duracion:
            seek_val = duracion

        # RF-VIS07: Si estaba reproduciendo, acumula el tiempo real antes del salto.
        # El salto NO suma tiempo a watchedSeconds.
        if estado_anterior == "PLAYING":
            sesion["watchedSeconds"] = sesion.get("watchedSeconds", 0) + segundos_reproducidos

        sesion["lastPositionSeconds"] = seek_val
        nuevo_estado = estado_anterior
    elif control_up == "END":
        nuevo_estado = "ENDED"
        if estado_anterior == "PLAYING":
            sesion["watchedSeconds"] = sesion.get("watchedSeconds", 0) + segundos_reproducidos
            sesion["lastPositionSeconds"] = sesion.get("lastPositionSeconds", 0) + segundos_reproducidos
        sesion["endedAt"] = ahora
    else:
        raise TransicionInvalida(f"Control inválido: '{control}'. Use START, PAUSE, SEEK o END.")

    # Acotar posición máxima a la duración
    if sesion["lastPositionSeconds"] > duracion:
        sesion["lastPositionSeconds"] = duracion

    # RF-VIS09: Completado si control = END o position / duration >= 0.90
    fue_completado_antes = sesion.get("completed", False)
    porcentaje = (sesion["lastPositionSeconds"] / duracion) if duracion > 0 else 0
    es_completado = (control_up == "END") or (porcentaje >= 0.90)

    sesion["state"] = nuevo_estado
    sesion["lastEventAt"] = ahora
    sesion["completed"] = es_completado
    if es_completado and not fue_completado_antes:
        sesion["completedAt"] = ahora

    # 1. Actualizar la sesión en viewing_sessions (histórico)
    db.viewing_sessions.update_one(
        {"_id": sesion["_id"]},
        {
            "$set": {
                "state": sesion["state"],
                "watchedSeconds": sesion["watchedSeconds"],
                "lastPositionSeconds": sesion["lastPositionSeconds"],
                "lastEventAt": sesion["lastEventAt"],
                "endedAt": sesion.get("endedAt"),
                "completed": sesion["completed"],
                "completedAt": sesion.get("completedAt"),
            }
        },
    )

    # 2. Actualizar el progreso actual en viewing_progress (un documento por pieza)
    db.viewing_progress.update_one(
        {
            "profileId": sesion["profileId"],
            "contentId": sesion["contentId"],
            "episodeId": sesion.get("episodeId"),
        },
        {
            "$set": {
                "profileId": sesion["profileId"],
                "contentId": sesion["contentId"],
                "episodeId": sesion.get("episodeId"),
                "contentType": sesion["contentType"],
                "lastPositionSeconds": sesion["lastPositionSeconds"],
                "durationSeconds": duracion,
                "completed": sesion["completed"],
                "completedAt": sesion.get("completedAt") if sesion["completed"] else None,
                "lastActivityAt": ahora,
                "lastSessionId": sesion["_id"],
            }
        },
        upsert=True,
    )

    return {
        "sessionId": sesion["_id"],
        "state": sesion["state"],
        "currentPositionSeconds": sesion["lastPositionSeconds"],
        "watchedSeconds": sesion["watchedSeconds"],
        "durationSeconds": duracion,
        "completed": sesion["completed"],
    }


def obtener_sesion(session_id, account_id=None):
    """Consulta los datos de una sesión activa o histórica con el título del contenido."""
    sesion = db.viewing_sessions.find_one({"_id": str(session_id)})
    if not sesion:
        raise ReferenciaInvalida(f"La sesión {session_id} no existe.")

    if account_id is not None and sesion.get("accountId") != account_id:
        raise PerfilNoAutorizado("La sesión no pertenece a la cuenta autenticada.")

    contenido = db.contents.find_one({"_id": sesion["contentId"]})
    titulo = contenido.get("title", "Contenido") if contenido else "Contenido"

    if sesion.get("episodeId") and contenido and contenido.get("type") == "SERIES":
        for s in contenido.get("seasons", []):
            for ep in s.get("episodes", []):
                if ep.get("episodeId") == sesion["episodeId"]:
                    titulo = f"{titulo}: {ep.get('title', '')}"
                    break

    sesion["title"] = titulo
    sesion["id"] = str(sesion["_id"])
    return sesion


def obtener_continuar_viendo(profile_id, account_id=None):
    """Obtiene los contenidos en progreso para un perfil (RF-VIS08, RF-VIS11).

    Filtra por completed = False, ordenados por lastActivityAt descendente.
    Excluye contenidos con status = RETIRED o no publicados (RF-VIS11).
    """
    asegurar_indices()
    verificar_perfil(profile_id, account_id)

    pipeline = [
        {"$match": {"profileId": int(profile_id), "completed": False}},
        {"$sort": {"lastActivityAt": -1}},
        {
            "$lookup": {
                "from": "contents",
                "localField": "contentId",
                "foreignField": "_id",
                "as": "content",
            }
        },
    ]

    items = []
    for doc in db.viewing_progress.aggregate(pipeline):
        content_arr = doc.get("content") or []
        if not content_arr:
            continue
        content_info = content_arr[0]

        # RF-VIS08 y RF-VIS11: Excluir retirados o no publicados de Continuar viendo
        status = content_info.get("status")
        if status == "RETIRED" or status != "PUBLISHED":
            continue

        titulo = content_info.get("title", "Sin título")
        content_type = content_info.get("type", "")
        episode_id = doc.get("episodeId")

        # Si es serie, resolver título del episodio
        if content_type == "SERIES" and episode_id:
            for s in content_info.get("seasons", []):
                for ep in s.get("episodes", []):
                    if ep.get("episodeId") == episode_id:
                        titulo = f"{titulo}: {ep.get('title', '')}"
                        break

        duracion = doc.get("durationSeconds", 0)
        posicion = doc.get("lastPositionSeconds", 0)
        porcentaje = round((posicion / duracion) * 100, 1) if duracion > 0 else 0

        items.append({
            "contentId": doc["contentId"],
            "episodeId": episode_id,
            "title": titulo,
            "coverUrl": content_info.get("coverUrl", ""),
            "contentType": content_type,
            "lastPositionSeconds": posicion,
            "durationSeconds": duracion,
            "percentage": porcentaje,
            "lastActivityAt": doc.get("lastActivityAt"),
            "lastSessionId": doc.get("lastSessionId"),
        })

    return items


def conciliar_progreso_perfil(profile_id, account_id=None, aplicar=False):
    """RNF07: reconstruye el progreso desde la sesión más reciente de cada pieza.

    Por defecto solo informa los cambios. Con aplicar=True los guarda.
    No modifica ni elimina documentos de viewing_sessions.
    """
    asegurar_indices()
    verificar_perfil(profile_id, account_id)
    sesiones = db.viewing_sessions.find({"profileId": int(profile_id)}).sort(
        [("lastEventAt", -1), ("startedAt", -1), ("_id", -1)]
    )
    ultimas = {}
    for sesion in sesiones:
        clave = (sesion["contentId"], sesion.get("episodeId"))
        if clave not in ultimas:
            ultimas[clave] = sesion

    resumen = {"revisados": len(ultimas), "faltantes": 0, "desactualizados": 0,
               "actualizados": 0, "sin_cambios": 0, "omitidos_por_fecha": 0,
               "simulacion": not aplicar}
    for (content_id, episode_id), sesion in ultimas.items():
        filtro = {"profileId": int(profile_id), "contentId": content_id,
                  "episodeId": episode_id}
        actual = db.viewing_progress.find_one(filtro)
        fecha_sesion = sesion.get("lastEventAt") or sesion.get("startedAt")
        fecha_actual = actual.get("lastActivityAt") if actual else None
        if actual and fecha_actual and fecha_sesion and fecha_actual > fecha_sesion:
            resumen["omitidos_por_fecha"] += 1
            continue

        esperado = {
            "profileId": int(profile_id),
            "contentId": content_id,
            "episodeId": episode_id,
            "contentType": sesion.get("contentType"),
            "lastPositionSeconds": sesion.get("lastPositionSeconds", 0),
            "durationSeconds": sesion.get("durationSeconds", 0),
            "completed": sesion.get("completed", False),
            "completedAt": sesion.get("completedAt") if sesion.get("completed") else None,
            "lastActivityAt": fecha_sesion,
            "lastSessionId": sesion["_id"],
        }
        if actual and all(actual.get(k) == v for k, v in esperado.items()):
            resumen["sin_cambios"] += 1
            continue
        resumen["desactualizados" if actual else "faltantes"] += 1
        if aplicar:
            # El filtro evita sustituir progreso que haya avanzado desde la lectura.
            if actual:
                condicion = {"_id": actual["_id"], "lastActivityAt": actual.get("lastActivityAt")}
                resultado = db.viewing_progress.update_one(condicion, {"$set": esperado})
                if resultado.matched_count:
                    resumen["actualizados"] += 1
            else:
                resultado = db.viewing_progress.update_one(
                    filtro,
                    {"$set": esperado}, upsert=True,
                )
                if resultado.upserted_id is not None or resultado.modified_count:
                    resumen["actualizados"] += 1
    return resumen


def cerrar_sesiones_inactivas(aplicar=False, ahora=None, session_ids=None):
    """RNF08: cierra sesiones sin controles recientes conservando su último estado guardado.

    Por defecto realiza una simulación. No agrega tiempo visualizado, no marca
    reproducciones como completadas y no modifica el progreso actual del perfil.
    session_ids permite limitar la operación a sesiones específicas durante pruebas.
    """
    minutos = int(settings.VIEWING_INACTIVITY_MINUTES)
    if minutos <= 0:
        raise ValueError("VIEWING_INACTIVITY_MINUTES debe ser mayor que cero.")

    ahora = ahora or timezone.now()
    if timezone.is_naive(ahora):
        ahora = timezone.make_aware(ahora, dt_timezone.utc)
    limite = ahora - timedelta(minutes=minutos)
    filtro = {
        "state": {"$in": ["PLAYING", "PAUSED"]},
        "lastEventAt": {"$lte": limite},
    }
    if session_ids is not None:
        filtro["_id"] = {"$in": list(session_ids)}

    resumen = {
        "simulacion": not aplicar,
        "minutos_inactividad": minutos,
        "candidatas": 0,
        "cerradas": 0,
        "omitidas_por_cambio": 0,
    }

    for sesion in db.viewing_sessions.find(filtro, {"_id": 1, "state": 1, "lastEventAt": 1}):
        resumen["candidatas"] += 1
        if not aplicar:
            continue

        # Solo cerrar si otro proceso no modificó el estado o el último evento.
        condicion = {
            "_id": sesion["_id"],
            "state": sesion["state"],
            "lastEventAt": sesion["lastEventAt"],
        }
        resultado = db.viewing_sessions.update_one(
            condicion,
            {"$set": {"state": "ENDED", "endedAt": ahora}},
        )
        if resultado.modified_count:
            resumen["cerradas"] += 1
        else:
            resumen["omitidas_por_cambio"] += 1

    return resumen
