"""Servicios del catálogo (RF-CAT01..09, RF-BUS01..05).

`Catalogo` recibe la colección `contents`, así las pruebas lo ejecutan sobre mongomock y
las vistas sobre el MongoDB del proyecto. No lee PostgreSQL: las vistas verifican perfil y
suscripción y le pasan `max_age_rating` leído en el servidor (RF-BUS04).

Métodos para otros módulos (Samuel, viewing):
    get_playable(content_id, episode_id=None) -> dict o None
    get_summaries(content_ids)                -> {contentId: summary}
"""
import math
import re
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError, PyMongoError

from catalog import documents
from catalog.errors import (BaseNoDisponible, ConflictoConcurrencia, ErrorValidacion, EstadoInvalido,
                            IdReutilizado, NoEncontrado, ParametroInvalido)
from catalog.normalize import escapar_prefijo, normalizar_texto
from catalog.schema import CLASIFICACIONES, TIPOS
from catalog.validation import errores_para_publicar, exigir_valido

PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 50
MAX_Q = 100
_NOMBRE_ATRIBUTO = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_IDIOMA = re.compile(r"^[a-z]{2}$")
_ORDEN = [("titleSearch", 1), ("_id", 1)]
_PROYECCION_RESUMEN = {"title": 1, "type": 1, "releaseYear": 1, "coverUrl": 1, "ageRating": 1}


def _ahora():
    # MongoDB guarda milisegundos: truncar evita diferencias en la condición optimista.
    t = datetime.now(timezone.utc)
    return t.replace(microsecond=(t.microsecond // 1000) * 1000)


def _con_base(funcion):
    """Convierte una caída de MongoDB en BaseNoDisponible (503) sin dejar cambios (RNF08)."""
    def envoltura(*args, **kwargs):
        try:
            return funcion(*args, **kwargs)
        except DuplicateKeyError as e:
            raise IdReutilizado("El identificador ya pertenece a otro contenido o episodio.") from e
        except PyMongoError as e:
            raise BaseNoDisponible("MongoDB no responde. Intente de nuevo más tarde.") from e
    envoltura.__name__ = funcion.__name__
    envoltura.__doc__ = funcion.__doc__
    return envoltura


def _entero(valor, campo, minimo=None, maximo=None, defecto=None):
    if valor in (None, ""):
        if defecto is None:
            return None
        return defecto
    try:
        n = int(valor)
    except (TypeError, ValueError):
        raise ParametroInvalido(f"{campo} debe ser un entero.")
    if (minimo is not None and n < minimo) or (maximo is not None and n > maximo):
        if maximo is None:
            raise ParametroInvalido(f"{campo} debe ser mayor o igual a {minimo}.")
        raise ParametroInvalido(f"{campo} debe estar entre {minimo} y {maximo}.")
    return n


class Catalogo:
    def __init__(self, coleccion, reloj=_ahora):
        self.coleccion = coleccion
        self.reloj = reloj

    # ------------------------------------------------------------------ administración

    @_con_base
    def obtener(self, content_id):
        doc = self.coleccion.find_one({"_id": str(content_id)})
        if doc is None:
            raise NoEncontrado(f"El contenido {content_id} no existe.")
        return doc

    @_con_base
    def listar(self, status=None, limite=200):
        """Resúmenes con estado para la pantalla de administración, ordenados por título."""
        filtro = {"status": status} if status else {}
        cursor = self.coleccion.find(filtro, _PROYECCION_RESUMEN | {"status": 1}).sort(_ORDEN).limit(limite)
        return [documents.a_resumen(d) | {"status": d.get("status")} for d in cursor]

    @_con_base
    def crear(self, datos, *, content_id=None, conservar_ids_episodios=False):
        """RF-CAT01: registra un contenido en DRAFT. Devuelve el documento guardado.

        `content_id` y `conservar_ids_episodios` son solo para la semilla (ids demo fijos);
        las vistas nunca los pasan (RF-CAT09).
        """
        if not isinstance(datos, dict):
            raise ErrorValidacion([{"field": "documento", "reason": "debe ser un objeto"}])
        ahora = self.reloj()
        doc = documents.nuevo_contenido(datos, ahora, content_id=content_id,
                                        conservar_ids_episodios=conservar_ids_episodios)
        exigir_valido(doc, ahora.year)
        self.coleccion.insert_one(doc)  # _id o episodeId repetido -> IdReutilizado (409)
        return doc

    def _reemplazar(self, actual, nuevo):
        """Escribe solo si nadie modificó el documento desde que se leyó."""
        filtro = {"_id": actual["_id"]}
        filtro["updatedAt"] = actual["updatedAt"] if "updatedAt" in actual else {"$exists": False}
        if self.coleccion.replace_one(filtro, nuevo).matched_count == 0:
            raise ConflictoConcurrencia("Otro administrador modificó el contenido. Recárguelo e intente de nuevo.")
        return nuevo

    @_con_base
    def actualizar(self, content_id, cambios):
        """RF-CAT01, RF-CAT08: actualiza campos (también atributos nuevos) de un contenido DRAFT o PUBLISHED."""
        if not isinstance(cambios, dict) or not cambios:
            raise ErrorValidacion([{"field": "cambios", "reason": "debe ser un objeto con al menos un campo"}])
        actual = self.obtener(content_id)
        if actual.get("status") == "RETIRED":
            raise EstadoInvalido("Un contenido retirado no se puede modificar.")
        ahora = self.reloj()
        nuevo = documents.aplicar_cambios(actual, cambios, ahora)
        exigir_valido(nuevo, ahora.year)
        if nuevo.get("status") == "PUBLISHED":
            errores = errores_para_publicar(nuevo)
            if errores:
                raise ErrorValidacion(errores)
        return self._reemplazar(actual, nuevo)

    @_con_base
    def agregar_atributo(self, content_id, nombre, valor):
        """RF-CAT08 / RNF11: agrega un atributo a un solo documento. Los demás no cambian."""
        if not isinstance(nombre, str) or not _NOMBRE_ATRIBUTO.match(nombre):
            raise ErrorValidacion([{"field": "attributeName",
                                    "reason": "debe empezar con letra y usar solo letras, dígitos o _"}])
        if nombre in documents.CAMPOS_PROTEGIDOS:
            raise ErrorValidacion([{"field": "attributeName", "reason": "es un campo que administra el servidor"}])
        if valor is None:
            raise ErrorValidacion([{"field": "attributeValue", "reason": "es obligatorio"}])
        return self.actualizar(content_id, {nombre: valor})

    @_con_base
    def publicar(self, content_id):
        """RF-CAT01: DRAFT -> PUBLISHED. Revalida el documento completo antes de publicar."""
        actual = self.obtener(content_id)
        if actual.get("status") != "DRAFT":
            raise EstadoInvalido(f"Solo se publica un contenido en DRAFT (estado actual: {actual.get('status')}).")
        ahora = self.reloj()
        exigir_valido(actual, ahora.year)
        errores = errores_para_publicar(actual)
        if errores:
            raise ErrorValidacion(errores)
        nuevo = dict(actual, status="PUBLISHED", publishedAt=ahora, updatedAt=ahora)
        return self._reemplazar(actual, nuevo)

    @_con_base
    def retirar(self, content_id):
        """RF-CAT01, RF-CAT09: lo marca RETIRED con retiredAt. El documento nunca se borra."""
        actual = self.obtener(content_id)
        if actual.get("status") == "RETIRED":
            raise EstadoInvalido("El contenido ya está retirado.")
        ahora = self.reloj()
        nuevo = dict(actual, status="RETIRED", retiredAt=ahora, updatedAt=ahora)
        return self._reemplazar(actual, nuevo)

    # ------------------------------------------------------------------ búsqueda

    @staticmethod
    def filtro_busqueda(max_age_rating, q=None, tipo=None, genero=None, idioma=None, anio=None):
        """Filtro de MongoDB para RF-BUS01, RF-BUS02 y RF-BUS04. Valida cada parámetro."""
        if max_age_rating not in CLASIFICACIONES:
            raise ParametroInvalido("La clasificación del perfil no es válida.")
        filtro = {"status": "PUBLISHED", "ageRating": {"$lte": max_age_rating}}
        if q is not None and str(q).strip():
            q = str(q).strip()
            if len(q) > MAX_Q:
                raise ParametroInvalido(f"q admite máximo {MAX_Q} caracteres.")
            if normalizar_texto(q):
                filtro["titleSearch"] = {"$regex": escapar_prefijo(q)}
        if tipo:
            tipo = str(tipo).upper()
            if tipo not in TIPOS:
                raise ParametroInvalido(f"type debe ser uno de {list(TIPOS)}.")
            filtro["type"] = tipo
        if genero:
            filtro["genres"] = str(genero).strip()
        if idioma:
            idioma = str(idioma).strip().lower()
            if not _IDIOMA.match(idioma):
                raise ParametroInvalido("language debe ser un código ISO 639-1 (por ejemplo es).")
            filtro["audioLanguages"] = idioma
        anio = _entero(anio, "year", 1888, 9999)
        if anio is not None:
            filtro["releaseYear"] = anio
        return filtro

    @_con_base
    def buscar(self, max_age_rating, q=None, tipo=None, genero=None, idioma=None, anio=None,
               page=1, page_size=PAGE_SIZE_DEFAULT):
        """RF-BUS01..04: búsqueda paginada. Solo PUBLISHED con ageRating <= clasificación del perfil."""
        page = _entero(page, "page", 1, None, defecto=1)
        page_size = _entero(page_size, "pageSize", 1, PAGE_SIZE_MAX, defecto=PAGE_SIZE_DEFAULT)
        filtro = self.filtro_busqueda(max_age_rating, q, tipo, genero, idioma, anio)
        total = self.coleccion.count_documents(filtro)
        cursor = (self.coleccion.find(filtro, _PROYECCION_RESUMEN).sort(_ORDEN)
                  .skip((page - 1) * page_size).limit(page_size))
        return {
            "items": [documents.a_resumen(d) for d in cursor],
            "page": page, "pageSize": page_size, "totalItems": total,
            "totalPages": math.ceil(total / page_size) if total else 0,
        }

    @_con_base
    def opciones_filtro(self, max_age_rating=None):
        """Géneros, idiomas de audio y años que existen en lo publicado, para los menús de búsqueda."""
        filtro = {"status": "PUBLISHED"}
        if max_age_rating is not None:
            filtro["ageRating"] = {"$lte": max_age_rating}
        return {
            "generos": sorted(self.coleccion.distinct("genres", filtro), key=normalizar_texto),
            "idiomas": sorted(self.coleccion.distinct("audioLanguages", filtro)),
            "anios": sorted(self.coleccion.distinct("releaseYear", filtro), reverse=True),
        }

    def _disponible(self, content_id, max_age_rating):
        doc = self.coleccion.find_one({"_id": str(content_id), "status": "PUBLISHED",
                                       "ageRating": {"$lte": max_age_rating}})
        if doc is None:
            raise NoEncontrado("El contenido no existe o no está disponible para este perfil.")
        return doc

    @_con_base
    def detalle(self, content_id, max_age_rating):
        """Detalle de un contenido disponible (cualquier tipo)."""
        return documents.a_detalle(self._disponible(content_id, max_age_rating))

    @_con_base
    def detalle_serie(self, content_id, max_age_rating):
        """RF-BUS05: temporadas y episodios ordenados. 404 si no es una serie disponible."""
        doc = self._disponible(content_id, max_age_rating)
        if doc.get("type") != "SERIES":
            raise NoEncontrado("El contenido no es una serie.")
        return {"contentId": doc["_id"], "title": doc.get("title"), "synopsis": doc.get("synopsis"),
                "ageRating": doc.get("ageRating"), "coverUrl": doc.get("coverUrl"),
                "seasons": documents.temporadas_ordenadas(doc)}

    # ------------------------------------------------------------------ para otros módulos

    @_con_base
    def get_playable(self, content_id, episode_id=None):
        """Datos que necesita la reproducción, o None si no existe el contenido o el episodio.

        No filtra por estado ni clasificación: decide quien llama (distingue RETIRED, RF-VIS11).
        Devuelve: contentId, type, title, status, ageRating, durationMinutes, durationSeconds,
        episodeId, episodeTitle, seasonNumber, episodeNumber.
        """
        doc = self.coleccion.find_one({"_id": str(content_id)})
        if doc is None:
            return None
        base = {"contentId": doc["_id"], "type": doc.get("type"), "title": doc.get("title"),
                "status": doc.get("status"), "ageRating": doc.get("ageRating"),
                "episodeId": None, "episodeTitle": None, "seasonNumber": None, "episodeNumber": None}
        if doc.get("type") != "SERIES":
            minutos = doc.get("durationMinutes", 0)
            return base | {"durationMinutes": minutos, "durationSeconds": minutos * 60}
        if episode_id is None:
            return None
        for t in doc.get("seasons", []):
            for ep in t.get("episodes", []):
                if ep.get("episodeId") == str(episode_id):
                    minutos = ep.get("durationMinutes", 0)
                    return base | {"durationMinutes": minutos, "durationSeconds": minutos * 60,
                                   "episodeId": ep["episodeId"], "episodeTitle": ep.get("title"),
                                   "seasonNumber": t.get("seasonNumber"),
                                   "episodeNumber": ep.get("episodeNumber")}
        return None

    @_con_base
    def get_summaries(self, content_ids):
        """{contentId: {contentId, title, type, releaseYear, coverUrl, ageRating, status}} en una sola consulta."""
        ids = list({str(i) for i in content_ids})
        if not ids:
            return {}
        cursor = self.coleccion.find({"_id": {"$in": ids}}, _PROYECCION_RESUMEN | {"status": 1})
        return {d["_id"]: documents.a_resumen(d) | {"status": d.get("status")} for d in cursor}


def catalogo_por_defecto():
    """Catálogo sobre el MongoDB configurado (dentro de Django, el mismo de cineconecta.mongo)."""
    from catalog.conexion import coleccion_contents
    return Catalogo(coleccion_contents())
