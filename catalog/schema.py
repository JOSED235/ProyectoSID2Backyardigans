"""Validador $jsonSchema de la colección contents (RF-CAT02..07, RF-CAT08, RNF11).

El esquema exige los campos comunes y, con `oneOf`, los del subtipo según `type`.
Ninguna parte usa `additionalProperties: false`: un atributo nuevo se puede guardar en los
documentos nuevos o editados sin migrar los existentes (RF-CAT08, RNF11).

La aplicación valida lo mismo y más en `validation.py` (año máximo, unicidad de temporadas
y episodios, formato de UUID), porque eso no se puede expresar en $jsonSchema o depende de la fecha.
"""

TIPOS = ("MOVIE", "SERIES", "DOCUMENTARY")
ESTADOS = ("DRAFT", "PUBLISHED", "RETIRED")
CLASIFICACIONES = (0, 7, 12, 16, 18)
TIPOS_FUENTE = ("FUENTE", "INSTITUCION")

# Campos comunes obligatorios para los tres tipos (RF-CAT02).
REQUERIDOS_COMUNES = (
    "_id", "type", "title", "synopsis", "releaseYear", "genres", "productionCountries",
    "audioLanguages", "ageRating", "coverUrl", "status", "createdAt",
)

# Campos obligatorios por tipo (RF-CAT03, RF-CAT04, RF-CAT06).
REQUERIDOS_POR_TIPO = {
    "MOVIE": ("durationMinutes", "directors", "cast"),
    "SERIES": ("seasons",),
    "DOCUMENTARY": ("durationMinutes", "directors", "topics"),
}

ENTERO = ["int", "long"]
_LISTA_TEXTO = {"bsonType": "array", "items": {"bsonType": "string", "minLength": 1}}
_LISTA_TEXTO_NO_VACIA = {"bsonType": "array", "minItems": 1, "items": {"bsonType": "string", "minLength": 1}}
_DURACION = {"bsonType": ENTERO, "minimum": 1, "description": "durationMinutes debe ser un entero mayor que 0"}

_PROPIEDADES_COMUNES = {
    "_id": {"bsonType": "string", "description": "contentId: UUID v4 generado por el servidor"},
    "type": {"enum": list(TIPOS)},
    "title": {"bsonType": "string", "minLength": 1, "maxLength": 200},
    "titleSearch": {"bsonType": "string", "description": "título sin tildes y en minúscula (RF-BUS01)"},
    "synopsis": {"bsonType": "string", "maxLength": 2000},
    "releaseYear": {"bsonType": ENTERO, "minimum": 1888},
    "genres": _LISTA_TEXTO_NO_VACIA,
    "productionCountries": {"bsonType": "array", "items": {"bsonType": "string", "pattern": "^[A-Z]{2}$"}},
    "audioLanguages": {"bsonType": "array", "items": {"bsonType": "string", "pattern": "^[a-z]{2}$"}},
    "subtitleLanguages": {"bsonType": "array", "items": {"bsonType": "string", "pattern": "^[a-z]{2}$"}},
    "ageRating": {"enum": list(CLASIFICACIONES)},
    "coverUrl": {"bsonType": "string", "pattern": "^https://"},
    "status": {"enum": list(ESTADOS)},
    "createdAt": {"bsonType": "date"},
    "updatedAt": {"bsonType": "date"},
    "publishedAt": {"bsonType": "date"},
    "retiredAt": {"bsonType": "date"},
}

_EPISODIO = {
    "bsonType": "object",
    "required": ["episodeId", "episodeNumber", "title", "synopsis", "durationMinutes"],
    "properties": {
        "episodeId": {"bsonType": "string"},
        "episodeNumber": {"bsonType": ENTERO, "minimum": 1},
        "title": {"bsonType": "string", "minLength": 1},
        "synopsis": {"bsonType": "string"},
        "durationMinutes": _DURACION,
    },
}

_TEMPORADA = {
    "bsonType": "object",
    "required": ["seasonNumber", "episodes"],
    "properties": {
        "seasonNumber": {"bsonType": ENTERO, "minimum": 1},
        "description": {"bsonType": "string"},
        "episodes": {"bsonType": "array", "items": _EPISODIO},
    },
}

_RAMAS = {
    "MOVIE": {
        "durationMinutes": _DURACION,
        "directors": _LISTA_TEXTO_NO_VACIA,
        "cast": {
            "bsonType": "array",
            "items": {
                "bsonType": "object",
                "required": ["actorName"],
                "properties": {
                    "actorName": {"bsonType": "string", "minLength": 1},
                    "characterName": {"bsonType": "string"},
                },
            },
        },
    },
    "SERIES": {
        "seasons": {"bsonType": "array", "items": _TEMPORADA},
    },
    "DOCUMENTARY": {
        "durationMinutes": _DURACION,
        "directors": _LISTA_TEXTO_NO_VACIA,
        "topics": _LISTA_TEXTO_NO_VACIA,
        "interviewees": _LISTA_TEXTO,
        "participatingSources": {
            "bsonType": "array",
            "items": {
                "bsonType": "object",
                "required": ["name", "kind"],
                "properties": {
                    "name": {"bsonType": "string", "minLength": 1},
                    "kind": {"enum": list(TIPOS_FUENTE)},
                },
            },
        },
    },
}


def _rama(tipo):
    rama = {
        "properties": {"type": {"enum": [tipo]}, **_RAMAS[tipo]},
        "required": list(REQUERIDOS_POR_TIPO[tipo]),
    }
    if tipo != "SERIES":
        # Películas y documentales son una sola pieza: sin temporadas.
        rama["not"] = {"required": ["seasons"]}
    return rama


ESQUEMA_CONTENTS = {
    "bsonType": "object",
    "required": list(REQUERIDOS_COMUNES),
    "properties": _PROPIEDADES_COMUNES,
    "oneOf": [_rama(t) for t in TIPOS],
}


def validador():
    """Documento `validator` para createCollection o collMod."""
    return {"$jsonSchema": ESQUEMA_CONTENTS}
