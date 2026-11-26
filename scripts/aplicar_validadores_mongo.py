"""Aplica los validadores $jsonSchema a las colecciones de visualización en MongoDB.

Colecciones gestionadas: my_list, viewing_sessions, viewing_progress.
No modifica la colección contents ni ninguna otra.

Comportamiento idempotente:
  - Si la colección no existe, la crea con el validador.
  - Si la colección ya existe, actualiza el validador mediante collMod.
  - Si el validador ya es idéntico, el comando collMod es un no-op de MongoDB.

Verificación de datos existentes:
  - Antes de aplicar, comprueba que los documentos existentes cumplen el esquema.
  - Si existen documentos inválidos, los reporta y no aplica el validador.

Ejecutar dentro de Docker:
  docker compose exec -T web sh -c "python manage.py shell < scripts/aplicar_validadores_mongo.py"
"""

from cineconecta.mongo import db

# ---------------------------------------------------------------------------
# Definición de los esquemas $jsonSchema
# ---------------------------------------------------------------------------

# Notas sobre bsonType:
#   - "int"  cubre BSON int32 (Python int normal, valores < 2^31)
#   - "long" cubre BSON int64 (Python bson.Int64, o Python int >= 2^31)
#   - ["int", "long"] cubre ambos, garantizando compatibilidad con IDs de
#     PostgreSQL (BIGSERIAL) que Django puede devolver como int32 o int64.
#   - "string" cubre cadenas UTF-8.
#   - "date" cubre fechas BSON (datetime de Python con tzinfo).
#   - "bool" cubre booleanos BSON.
#   - "null" permite el valor null/None explícito en campos opcionales.

# ---------------------------------------------------------------------------
# my_list
# ---------------------------------------------------------------------------
# Campos según docs/modelo-de-datos.md y viewing/services.py:
#   profileId   : int (FK de PostgreSQL, clave del índice único)
#   contentId   : string (UUID del contenido en MongoDB)
#   addedAt     : date (timestamp UTC de cuando se agregó)
# No tiene campos opcionales; los tres son obligatorios.

SCHEMA_MY_LIST = {
    "bsonType": "object",
    "required": ["profileId", "contentId", "addedAt"],
    "additionalProperties": True,
    "properties": {
        "profileId": {
            "bsonType": ["int", "long"],
            "minimum": 1,
            "description": "ID del perfil en PostgreSQL. Obligatorio. Entero positivo."
        },
        "contentId": {
            "bsonType": "string",
            "description": "UUID del contenido en la colección contents. Obligatorio."
        },
        "addedAt": {
            "bsonType": "date",
            "description": "Fecha y hora UTC en que el contenido fue agregado a Mi lista. Obligatorio."
        }
    }
}

# ---------------------------------------------------------------------------
# viewing_sessions
# ---------------------------------------------------------------------------
# Campos según docs/modelo-de-datos.md y viewing/services.py (iniciar_sesion_reproduccion):
# Obligatorios en todo documento:
#   _id                  : string (UUID v4 generado por el servidor)
#   profileId            : int/long
#   accountId            : int/long
#   contentId            : string
#   contentType          : string (enum MOVIE | SERIES | DOCUMENTARY)
#   subscriptionIdAtStart: int/long
#   planIdAtStart        : int/long
#   startedAt            : date
#   state                : string (enum PLAYING | PAUSED | ENDED)
#   lastEventAt          : date
#   watchedSeconds       : int/long (>= 0)
#   lastPositionSeconds  : int/long (>= 0)
#   durationSeconds      : int/long (>= 0)
#   completed            : bool
# Campos que admiten null:
#   episodeId            : string | null  (null para películas y documentales)
#   endedAt              : date | null    (null mientras la sesión no ha terminado)
#   completedAt          : date | null    (null hasta que se complete)

SCHEMA_VIEWING_SESSIONS = {
    "bsonType": "object",
    "required": [
        "_id", "profileId", "accountId", "contentId", "contentType",
        "subscriptionIdAtStart", "planIdAtStart", "startedAt", "state",
        "lastEventAt", "watchedSeconds", "lastPositionSeconds",
        "durationSeconds", "completed", "episodeId", "endedAt"
    ],
    "additionalProperties": True,
    "properties": {
        "_id": {
            "bsonType": "string",
            "description": "UUID v4 de la sesión generado por el servidor. Obligatorio."
        },
        "profileId": {
            "bsonType": ["int", "long"],
            "minimum": 1,
            "description": "ID del perfil en PostgreSQL. Obligatorio."
        },
        "accountId": {
            "bsonType": ["int", "long"],
            "minimum": 1,
            "description": "ID de la cuenta en PostgreSQL. Obligatorio."
        },
        "contentId": {
            "bsonType": "string",
            "description": "UUID del contenido reproducido. Obligatorio."
        },
        "episodeId": {
            "bsonType": ["string", "null"],
            "description": "UUID del episodio. Null para películas y documentales."
        },
        "contentType": {
            "enum": ["MOVIE", "SERIES", "DOCUMENTARY"],
            "description": "Tipo del contenido. Obligatorio. Valores permitidos: MOVIE, SERIES, DOCUMENTARY."
        },
        "subscriptionIdAtStart": {
            "bsonType": ["int", "long"],
            "minimum": 1,
            "description": "ID de la suscripción vigente al iniciar la sesión. Obligatorio."
        },
        "planIdAtStart": {
            "bsonType": ["int", "long"],
            "minimum": 1,
            "description": "ID del plan vigente al iniciar la sesión. Obligatorio."
        },
        "startedAt": {
            "bsonType": "date",
            "description": "Fecha y hora UTC de inicio de la sesión. Obligatorio."
        },
        "endedAt": {
            "bsonType": ["date", "null"],
            "description": "Fecha y hora UTC de fin de la sesión. Null mientras no ha terminado."
        },
        "state": {
            "enum": ["PLAYING", "PAUSED", "ENDED"],
            "description": "Estado actual de la sesión. Obligatorio. Valores: PLAYING, PAUSED, ENDED."
        },
        "lastEventAt": {
            "bsonType": "date",
            "description": "Fecha y hora UTC del último evento de control. Obligatorio."
        },
        "watchedSeconds": {
            "bsonType": ["int", "long"],
            "minimum": 0,
            "description": "Segundos reales reproducidos (excluye saltos SEEK). Obligatorio. >= 0."
        },
        "lastPositionSeconds": {
            "bsonType": ["int", "long"],
            "minimum": 0,
            "description": "Última posición alcanzada en segundos. Obligatorio. >= 0."
        },
        "durationSeconds": {
            "bsonType": ["int", "long"],
            "minimum": 0,
            "description": "Duración total del contenido en segundos. Obligatorio. >= 0."
        },
        "completed": {
            "bsonType": "bool",
            "description": "Indica si la reproducción se completó (>= 90 % o control END). Obligatorio."
        },
        "completedAt": {
            "bsonType": ["date", "null"],
            "description": "Fecha y hora UTC en que se marcó como completado. Null si no se ha completado."
        }
    }
}

# ---------------------------------------------------------------------------
# viewing_progress
# ---------------------------------------------------------------------------
# Campos según docs/modelo-de-datos.md y viewing/services.py (procesar_control_reproduccion):
# Obligatorios:
#   profileId           : int/long
#   contentId           : string
#   contentType         : string (enum MOVIE | SERIES | DOCUMENTARY)
#   lastPositionSeconds : int/long (>= 0)
#   durationSeconds     : int/long (>= 0)
#   completed           : bool
#   lastActivityAt      : date
#   lastSessionId       : string (UUID de la sesión más reciente)
# Campos que admiten null:
#   episodeId           : string | null  (null para películas y documentales)
#   completedAt         : date | null    (null hasta que se complete)

SCHEMA_VIEWING_PROGRESS = {
    "bsonType": "object",
    "required": [
        "profileId", "contentId", "contentType",
        "lastPositionSeconds", "durationSeconds",
        "completed", "lastActivityAt", "lastSessionId", "episodeId", "completedAt"
    ],
    "additionalProperties": True,
    "properties": {
        "profileId": {
            "bsonType": ["int", "long"],
            "minimum": 1,
            "description": "ID del perfil en PostgreSQL. Obligatorio."
        },
        "contentId": {
            "bsonType": "string",
            "description": "UUID del contenido. Obligatorio."
        },
        "episodeId": {
            "bsonType": ["string", "null"],
            "description": "UUID del episodio. Null para películas y documentales."
        },
        "contentType": {
            "enum": ["MOVIE", "SERIES", "DOCUMENTARY"],
            "description": "Tipo del contenido. Obligatorio. Valores: MOVIE, SERIES, DOCUMENTARY."
        },
        "lastPositionSeconds": {
            "bsonType": ["int", "long"],
            "minimum": 0,
            "description": "Última posición alcanzada en segundos. Obligatorio. >= 0."
        },
        "durationSeconds": {
            "bsonType": ["int", "long"],
            "minimum": 0,
            "description": "Duración total en segundos. Obligatorio. >= 0."
        },
        "completed": {
            "bsonType": "bool",
            "description": "Indica si se completó la reproducción. Obligatorio."
        },
        "completedAt": {
            "bsonType": ["date", "null"],
            "description": "Fecha y hora UTC de completado. Null si no se ha completado."
        },
        "lastActivityAt": {
            "bsonType": "date",
            "description": "Fecha y hora UTC de la última actividad de reproducción. Obligatorio."
        },
        "lastSessionId": {
            "bsonType": "string",
            "description": "UUID de la sesión de reproducción más reciente. Obligatorio."
        }
    }
}

# ---------------------------------------------------------------------------
# Mapa colección -> esquema
# ---------------------------------------------------------------------------

VALIDADORES = {
    "my_list": SCHEMA_MY_LIST,
    "viewing_sessions": SCHEMA_VIEWING_SESSIONS,
    "viewing_progress": SCHEMA_VIEWING_PROGRESS,
}

# ---------------------------------------------------------------------------
# Funciones
# ---------------------------------------------------------------------------

def _verificar_documentos_existentes(nombre, esquema):
    """Comprueba si los documentos existentes cumplen el esquema propuesto.

    Usa $jsonSchema directamente en una consulta para detectar documentos
    que no cumplirían la validación. No modifica ningún documento.

    Devuelve la lista de _id que fallarían (vacía si todos son válidos).
    """
    invalidos = list(db[nombre].find(
        {"$nor": [{"$jsonSchema": esquema}]},
        {"_id": 1}
    ))
    return invalidos


def _aplicar_validador(nombre, esquema):
    """Crea la colección con validador si no existe, o actualiza via collMod."""
    colecciones_existentes = db.list_collection_names()
    if nombre not in colecciones_existentes:
        db.create_collection(
            nombre,
            validator={"$jsonSchema": esquema},
            validationLevel="strict",
            validationAction="error",
        )
        return "creada"
    else:
        db.command({
            "collMod": nombre,
            "validator": {"$jsonSchema": esquema},
            "validationLevel": "strict",
            "validationAction": "error",
        })
        return "actualizada"


def aplicar_todos():
    """Aplica los validadores de las tres colecciones de visualización."""
    print("=" * 60)
    print("Aplicando validadores $jsonSchema — colecciones de visualización")
    print("=" * 60)

    hay_invalidos = False
    for nombre, esquema in VALIDADORES.items():
        print(f"\n--- {nombre} ---")

        # 1. Verificar documentos existentes
        invalidos = _verificar_documentos_existentes(nombre, esquema)
        total = db[nombre].count_documents({})

        if invalidos:
            print(f"  ⚠  {len(invalidos)} de {total} documentos no cumplen el esquema:")
            for doc in invalidos:
                print(f"       _id: {doc['_id']}")
            print(f"  ✗  Validador NO aplicado en '{nombre}'. Corregir los documentos antes de continuar.")
            hay_invalidos = True
            continue

        print(f"  ✔  {total} documentos existentes cumplen el esquema.")

    if hay_invalidos:
        raise RuntimeError("No se aplicó ningún validador: existen documentos inválidos.")

    for nombre, esquema in VALIDADORES.items():
        # 2. Aplicar validador
        accion = _aplicar_validador(nombre, esquema)
        print(f"  ✔  Colección {accion}: validador strict/error aplicado.")

    print("\n" + "=" * 60)
    print("Proceso finalizado.")
    print("=" * 60)


aplicar_todos()
