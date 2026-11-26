"""Construcción de documentos de contents y representaciones de salida.

RF-CAT09: contentId y episodeId los genera el servidor (UUID v4) y nunca se reciben del cliente.
Al editar una serie, un episodio solo puede traer un episodeId que ya pertenecía a esa serie;
los episodeId de episodios quitados se guardan en `retiredEpisodeIds` y no se vuelven a usar.
"""
import copy
import uuid

from catalog.errors import ErrorValidacion, IdReutilizado
from catalog.normalize import (codigo_idioma, codigo_pais, entero, limpiar_cadena, limpiar_lista,
                               normalizar_texto)
from catalog.schema import REQUERIDOS_COMUNES, REQUERIDOS_POR_TIPO

# Campos que administra el servidor: el cliente no puede enviarlos.
CAMPOS_PROTEGIDOS = ("_id", "contentId", "type", "status", "createdAt", "updatedAt", "publishedAt",
                     "retiredAt", "titleSearch", "retiredEpisodeIds")


def nuevo_id():
    return str(uuid.uuid4())


def _limpiar_objeto(obj):
    return {k: limpiar_cadena(v) for k, v in obj.items()} if isinstance(obj, dict) else obj


def preparar_entrada(datos):
    """Normaliza la entrada del administrador sin validarla (eso lo hace validation)."""
    d = {k: limpiar_cadena(v) for k, v in copy.deepcopy(datos).items()}
    for campo in ("genres", "directors", "topics", "interviewees"):
        if campo in d:
            d[campo] = limpiar_lista(d[campo])
    if "productionCountries" in d:
        d["productionCountries"] = limpiar_lista(d["productionCountries"], codigo_pais)
    for campo in ("audioLanguages", "subtitleLanguages"):
        if campo in d:
            d[campo] = limpiar_lista(d[campo], codigo_idioma)
    for campo in ("releaseYear", "ageRating", "durationMinutes"):
        if campo in d:
            d[campo] = entero(d[campo])
    if isinstance(d.get("type"), str):
        d["type"] = d["type"].upper()
    for campo in ("cast", "participatingSources"):
        if isinstance(d.get(campo), list):
            d[campo] = [_limpiar_objeto(x) for x in d[campo]]
    if isinstance(d.get("seasons"), list):
        temporadas = []
        for t in d["seasons"]:
            if isinstance(t, dict):
                t = _limpiar_objeto(t)
                t["seasonNumber"] = entero(t.get("seasonNumber"))
                t.setdefault("description", "")
                episodios = t.get("episodes", [])
                if isinstance(episodios, list):
                    t["episodes"] = [_limpiar_episodio(e) for e in episodios]
            temporadas.append(t)
        d["seasons"] = temporadas
    return d


def _limpiar_episodio(ep):
    if not isinstance(ep, dict):
        return ep
    ep = _limpiar_objeto(ep)
    for campo in ("episodeNumber", "durationMinutes"):
        if campo in ep:
            ep[campo] = entero(ep[campo])
    ep.setdefault("synopsis", "")
    return ep


def _rechazar_protegidos(datos):
    errores = [{"field": c, "reason": "lo administra el servidor y no se puede enviar"}
               for c in CAMPOS_PROTEGIDOS if c in datos and c != "type"]
    if errores:
        raise ErrorValidacion(errores)


def _episodios(doc):
    for t in doc.get("seasons", []) or []:
        if isinstance(t, dict):
            for ep in t.get("episodes", []) or []:
                if isinstance(ep, dict):
                    yield ep


def nuevo_contenido(datos, ahora, *, content_id=None, conservar_ids_episodios=False):
    """Documento DRAFT listo para validar. `content_id` y `conservar_ids_episodios` son solo para la semilla."""
    _rechazar_protegidos(datos)
    doc = preparar_entrada(datos)
    if not conservar_ids_episodios:
        enviados = [ep for ep in _episodios(doc) if "episodeId" in ep]
        if enviados:
            raise ErrorValidacion([{"field": "episodeId", "reason": "lo genera el servidor y no se puede enviar"}])
    for ep in _episodios(doc):
        ep.setdefault("episodeId", nuevo_id())
    doc["_id"] = content_id or nuevo_id()
    doc.setdefault("subtitleLanguages", [])
    doc["status"] = "DRAFT"
    doc["createdAt"] = ahora
    doc["updatedAt"] = ahora
    doc["titleSearch"] = normalizar_texto(doc.get("title", ""))
    return doc


def aplicar_cambios(actual, cambios, ahora):
    """Documento resultante de actualizar `actual` con `cambios` (RF-CAT01, RF-CAT08).

    Un valor None quita un atributo opcional. No se puede cambiar el tipo ni los campos del servidor.
    """
    if "type" in cambios and str(cambios["type"]).upper() != actual.get("type"):
        raise ErrorValidacion([{"field": "type", "reason": "no se puede cambiar el tipo de un contenido"}])
    _rechazar_protegidos(cambios)
    cambios = preparar_entrada({k: v for k, v in cambios.items() if k != "type"})

    nuevo = copy.deepcopy(actual)
    obligatorios = set(REQUERIDOS_COMUNES) | set(REQUERIDOS_POR_TIPO.get(actual.get("type"), ()))
    for campo, valor in cambios.items():
        if valor is None:
            if campo in obligatorios:
                raise ErrorValidacion([{"field": campo, "reason": "es obligatorio y no se puede quitar"}])
            nuevo.pop(campo, None)
        else:
            nuevo[campo] = valor

    if "seasons" in cambios and cambios["seasons"] is not None:
        _asignar_ids_episodios(actual, nuevo)
    nuevo["updatedAt"] = ahora
    nuevo["titleSearch"] = normalizar_texto(nuevo.get("title", ""))
    return nuevo


def _asignar_ids_episodios(actual, nuevo):
    previos = {ep.get("episodeId") for ep in _episodios(actual)}
    retirados = set(actual.get("retiredEpisodeIds", []))
    usados = set()
    for ep in _episodios(nuevo):
        eid = ep.get("episodeId")
        if eid is None:
            ep["episodeId"] = nuevo_id()
            continue
        if eid in retirados or eid not in previos:
            raise IdReutilizado(f"El episodeId {eid} no pertenece a un episodio vigente de esta serie.")
        usados.add(eid)
    quitados = sorted(previos - usados - {None})
    if quitados or retirados:
        nuevo["retiredEpisodeIds"] = sorted(retirados | set(quitados))


def a_resumen(doc):
    """Estructura de un resultado de búsqueda (RF-BUS01)."""
    return {
        "contentId": doc["_id"], "title": doc.get("title"), "type": doc.get("type"),
        "releaseYear": doc.get("releaseYear"), "coverUrl": doc.get("coverUrl"),
        "ageRating": doc.get("ageRating"),
    }


def temporadas_ordenadas(doc):
    """Temporadas por seasonNumber y episodios por episodeNumber (RF-BUS05)."""
    temporadas = []
    for t in sorted(doc.get("seasons", []), key=lambda t: t.get("seasonNumber", 0)):
        episodios = sorted(t.get("episodes", []), key=lambda e: e.get("episodeNumber", 0))
        temporadas.append({
            "seasonNumber": t.get("seasonNumber"), "description": t.get("description", ""),
            "episodes": [{k: e.get(k) for k in ("episodeId", "episodeNumber", "title", "synopsis",
                                                 "durationMinutes")} for e in episodios],
        })
    return temporadas


def a_detalle(doc):
    """Contenido completo para mostrar: contentId en lugar de _id y sin campos internos."""
    detalle = {k: v for k, v in doc.items() if k not in ("_id", "titleSearch", "retiredEpisodeIds")}
    detalle = {"contentId": doc["_id"], **detalle}
    if doc.get("type") == "SERIES":
        detalle["seasons"] = temporadas_ordenadas(doc)
    return detalle
