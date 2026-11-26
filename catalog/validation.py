"""Validación de contenidos en la aplicación (RF-CAT02..07).

Repite las reglas del $jsonSchema (para dar errores claros antes de escribir) y agrega las que
el esquema no puede expresar: año máximo (año actual + 1), temporadas y episodios repetidos
(RF-CAT05), episodeId repetido dentro de la serie y formato UUID v4.

Devuelve una lista de errores [{field, reason}] como pide RF-CAT07; vacía si el documento es válido.
"""
import re

from catalog.errors import ErrorValidacion
from catalog.schema import CLASIFICACIONES, ESTADOS, TIPOS, TIPOS_FUENTE

ANIO_MINIMO = 1888
MAX_TITULO = 200
MAX_SINOPSIS = 2000

_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_PAIS = re.compile(r"^[A-Z]{2}$")
_IDIOMA = re.compile(r"^[a-z]{2}$")
_URL_HTTPS = re.compile(r"^https://[^\s/]+\.[^\s/]+(/\S*)?$")


def es_uuid(valor):
    """Formato UUID canónico. Los ids nuevos son v4; los demo de la semilla de visualización son fijos."""
    return isinstance(valor, str) and bool(_UUID.match(valor))


def _es_entero(v):
    return isinstance(v, int) and not isinstance(v, bool)


class _Errores:
    def __init__(self):
        self.lista = []

    def add(self, campo, motivo):
        self.lista.append({"field": campo, "reason": motivo})


def _texto(doc, campo, e, *, obligatorio=True, minimo=0, maximo=None, ruta=None):
    ruta = ruta or campo
    if campo not in doc:
        if obligatorio:
            e.add(ruta, "es obligatorio")
        return
    v = doc[campo]
    if not isinstance(v, str):
        e.add(ruta, "debe ser texto")
    elif len(v) < minimo:
        e.add(ruta, "no puede estar vacío" if minimo == 1 else f"debe tener al menos {minimo} caracteres")
    elif maximo is not None and len(v) > maximo:
        e.add(ruta, f"admite máximo {maximo} caracteres")


def _entero_positivo(doc, campo, e, ruta, minimo=1):
    if campo not in doc:
        e.add(ruta, "es obligatorio")
    elif not _es_entero(doc[campo]) or doc[campo] < minimo:
        e.add(ruta, f"debe ser un entero mayor o igual a {minimo}")


def _lista_texto(doc, campo, e, *, obligatorio=True, minimo=0, patron=None, formato=""):
    if campo not in doc:
        if obligatorio:
            e.add(campo, "es obligatorio")
        return
    v = doc[campo]
    if not isinstance(v, list):
        e.add(campo, "debe ser una lista")
        return
    if len(v) < minimo:
        e.add(campo, f"debe tener al menos {minimo} elemento" + ("s" if minimo > 1 else ""))
    for i, item in enumerate(v):
        if not isinstance(item, str) or not item:
            e.add(f"{campo}[{i}]", "debe ser texto no vacío")
        elif patron is not None and not patron.match(item):
            e.add(f"{campo}[{i}]", f"'{item}' no es un código {formato} válido")


def _nombres_de_campo(doc, e, prefijo=""):
    """MongoDB no admite nombres que empiecen por $ o contengan punto."""
    if isinstance(doc, dict):
        for k, v in doc.items():
            if not isinstance(k, str) or k.startswith("$") or "." in k or not k:
                e.add(f"{prefijo}{k}", "nombre de atributo no permitido ($ inicial o punto)")
            _nombres_de_campo(v, e, f"{prefijo}{k}.")
    elif isinstance(doc, list):
        for i, v in enumerate(doc):
            _nombres_de_campo(v, e, f"{prefijo[:-1]}[{i}].")


def _comunes(doc, e, anio_actual):
    _texto(doc, "title", e, minimo=1, maximo=MAX_TITULO)
    _texto(doc, "synopsis", e, maximo=MAX_SINOPSIS)

    if "releaseYear" not in doc:
        e.add("releaseYear", "es obligatorio")
    elif not _es_entero(doc["releaseYear"]):
        e.add("releaseYear", "debe ser un entero")
    elif not ANIO_MINIMO <= doc["releaseYear"] <= anio_actual + 1:
        e.add("releaseYear", f"debe estar entre {ANIO_MINIMO} y {anio_actual + 1}")

    _lista_texto(doc, "genres", e, minimo=1)
    _lista_texto(doc, "productionCountries", e, minimo=1, patron=_PAIS, formato="ISO 3166-1 alfa-2")
    _lista_texto(doc, "audioLanguages", e, minimo=1, patron=_IDIOMA, formato="ISO 639-1")
    _lista_texto(doc, "subtitleLanguages", e, obligatorio=False, patron=_IDIOMA, formato="ISO 639-1")

    if "ageRating" not in doc:
        e.add("ageRating", "es obligatorio")
    elif not _es_entero(doc["ageRating"]) or doc["ageRating"] not in CLASIFICACIONES:
        e.add("ageRating", f"debe ser uno de {list(CLASIFICACIONES)}")

    if "coverUrl" not in doc:
        e.add("coverUrl", "es obligatorio")
    elif not isinstance(doc["coverUrl"], str) or not _URL_HTTPS.match(doc["coverUrl"]):
        e.add("coverUrl", "debe ser una URL https")

    if "status" in doc and doc["status"] not in ESTADOS:
        e.add("status", f"debe ser uno de {list(ESTADOS)}")


def _pelicula(doc, e):
    _entero_positivo(doc, "durationMinutes", e, "durationMinutes")
    _lista_texto(doc, "directors", e, minimo=1)
    if "cast" not in doc:
        e.add("cast", "es obligatorio")
    elif not isinstance(doc["cast"], list):
        e.add("cast", "debe ser una lista")
    else:
        for i, actor in enumerate(doc["cast"]):
            if not isinstance(actor, dict):
                e.add(f"cast[{i}]", "debe ser un objeto con actorName")
                continue
            _texto(actor, "actorName", e, minimo=1, ruta=f"cast[{i}].actorName")
            _texto(actor, "characterName", e, obligatorio=False, ruta=f"cast[{i}].characterName")


def _documental(doc, e):
    _entero_positivo(doc, "durationMinutes", e, "durationMinutes")
    _lista_texto(doc, "directors", e, minimo=1)
    _lista_texto(doc, "topics", e, minimo=1)
    _lista_texto(doc, "interviewees", e, obligatorio=False)
    fuentes = doc.get("participatingSources")
    if fuentes is None:
        return
    if not isinstance(fuentes, list):
        e.add("participatingSources", "debe ser una lista")
        return
    for i, f in enumerate(fuentes):
        if not isinstance(f, dict):
            e.add(f"participatingSources[{i}]", "debe ser un objeto con name y kind")
            continue
        _texto(f, "name", e, minimo=1, ruta=f"participatingSources[{i}].name")
        if f.get("kind") not in TIPOS_FUENTE:
            e.add(f"participatingSources[{i}].kind", f"debe ser uno de {list(TIPOS_FUENTE)}")


def _serie(doc, e, exigir_ids):
    if "seasons" not in doc:
        e.add("seasons", "es obligatorio")
        return
    temporadas = doc["seasons"]
    if not isinstance(temporadas, list):
        e.add("seasons", "debe ser una lista")
        return
    numeros_temporada = set()
    ids_episodio = set()
    for i, t in enumerate(temporadas):
        ruta = f"seasons[{i}]"
        if not isinstance(t, dict):
            e.add(ruta, "debe ser un objeto")
            continue
        _entero_positivo(t, "seasonNumber", e, f"{ruta}.seasonNumber")
        numero = t.get("seasonNumber")
        if _es_entero(numero):
            if numero in numeros_temporada:  # RF-CAT05
                e.add(f"{ruta}.seasonNumber", f"Temporada {numero} repetida")
            numeros_temporada.add(numero)
        _texto(t, "description", e, obligatorio=False, ruta=f"{ruta}.description")

        episodios = t.get("episodes", [])
        if not isinstance(episodios, list):
            e.add(f"{ruta}.episodes", "debe ser una lista")
            continue
        numeros_episodio = set()
        for j, ep in enumerate(episodios):
            rep = f"{ruta}.episodes[{j}]"
            if not isinstance(ep, dict):
                e.add(rep, "debe ser un objeto")
                continue
            _entero_positivo(ep, "episodeNumber", e, f"{rep}.episodeNumber")
            n = ep.get("episodeNumber")
            if _es_entero(n):
                if n in numeros_episodio:  # RF-CAT05
                    e.add(f"{rep}.episodeNumber", f"Episodio {n} repetido en la temporada {numero}")
                numeros_episodio.add(n)
            _texto(ep, "title", e, minimo=1, ruta=f"{rep}.title")
            _texto(ep, "synopsis", e, ruta=f"{rep}.synopsis")
            _entero_positivo(ep, "durationMinutes", e, f"{rep}.durationMinutes")
            if "episodeId" in ep:
                if not es_uuid(ep["episodeId"]):
                    e.add(f"{rep}.episodeId", "debe ser un UUID")
                elif ep["episodeId"] in ids_episodio:  # RF-CAT09
                    e.add(f"{rep}.episodeId", "episodeId repetido dentro de la serie")
                ids_episodio.add(ep.get("episodeId"))
            elif exigir_ids:
                e.add(f"{rep}.episodeId", "es obligatorio")


def validar_contenido(doc, anio_actual, *, exigir_ids=True):
    """Lista de errores del documento. `exigir_ids=False` valida una entrada antes de asignar ids."""
    e = _Errores()
    if not isinstance(doc, dict):
        e.add("documento", "debe ser un objeto")
        return e.lista
    _nombres_de_campo(doc, e)

    tipo = doc.get("type")
    if tipo not in TIPOS:
        e.add("type", f"debe ser uno de {list(TIPOS)}")
    _comunes(doc, e, anio_actual)

    if tipo == "MOVIE":
        _pelicula(doc, e)
    elif tipo == "DOCUMENTARY":
        _documental(doc, e)
    elif tipo == "SERIES":
        _serie(doc, e, exigir_ids)
    if tipo in ("MOVIE", "DOCUMENTARY") and "seasons" in doc:
        e.add("seasons", "solo las series tienen temporadas")
    if exigir_ids and not es_uuid(doc.get("_id")):
        e.add("contentId", "debe ser un UUID")
    return e.lista


def exigir_valido(doc, anio_actual, *, exigir_ids=True):
    errores = validar_contenido(doc, anio_actual, exigir_ids=exigir_ids)
    if errores:
        raise ErrorValidacion(errores)


def errores_para_publicar(doc):
    """Reglas extra para publicar: una serie debe tener al menos un episodio."""
    if doc.get("type") == "SERIES":
        if not any(t.get("episodes") for t in doc.get("seasons", [])):
            return [{"field": "seasons", "reason": "una serie publicada debe tener al menos un episodio"}]
    return []
