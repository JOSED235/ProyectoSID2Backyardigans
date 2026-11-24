"""Crea o actualiza la colección contents con su validador e índices (RP14, RNF09).

Uso:
    python -m catalog.setup_db              # colección, validador, índices y titleSearch faltantes
    python -m catalog.setup_db --comprobar  # además intenta insertar documentos inválidos

Es idempotente: si la colección ya existe (por ejemplo la creó la semilla de visualización)
aplica el validador con collMod y no toca los documentos, salvo completar `titleSearch`.
"""
import argparse
import sys

from pymongo import ASCENDING, DESCENDING
from pymongo.errors import CollectionInvalid, OperationFailure, WriteError

from catalog.normalize import normalizar_texto
from catalog.schema import validador

COLECCION = "contents"

# (nombre, claves, opciones). La justificación de cada uno está en docs/modelo_documental.md.
INDICES = [
    # Búsqueda por prefijo de título (RF-BUS01/04): igualdad (status), orden (titleSearch, _id)
    # y rango (ageRating) en el orden ESR; la paginación sale ordenada del índice.
    ("ix_contents_busqueda",
     [("status", ASCENDING), ("titleSearch", ASCENDING), ("_id", ASCENDING), ("ageRating", ASCENDING)], {}),
    # Navegación con filtros de tipo y año (RF-BUS02).
    ("ix_contents_navegacion",
     [("status", ASCENDING), ("type", ASCENDING), ("releaseYear", DESCENDING)], {}),
    # Un índice compuesto no admite dos arreglos, por eso géneros e idiomas van aparte.
    ("ix_contents_generos", [("genres", ASCENDING)], {}),
    ("ix_contents_audio", [("audioLanguages", ASCENDING)], {}),
    # RF-CAT09: un episodeId no puede aparecer en dos contenidos distintos.
    ("ux_contents_episode_id", [("seasons.episodes.episodeId", ASCENDING)],
     {"unique": True, "partialFilterExpression": {"seasons.episodes.episodeId": {"$exists": True}}}),
]

NOMBRES_INDICES = [nombre for nombre, _, _ in INDICES]


def aplicar_validador(db):
    """Crea la colección con el validador o lo actualiza si ya existe. Devuelve 'creada' o 'actualizada'."""
    opciones = {"validator": validador(), "validationLevel": "strict", "validationAction": "error"}
    if COLECCION not in db.list_collection_names():
        try:
            db.create_collection(COLECCION, **opciones)
            return "creada"
        except CollectionInvalid:
            pass  # otro proceso la creó entre la consulta y la creación
    db.command("collMod", COLECCION, **opciones)
    return "actualizada"


def crear_indices(coleccion):
    for nombre, claves, opciones in INDICES:
        coleccion.create_index(claves, name=nombre, **opciones)
    return list(NOMBRES_INDICES)


def borrar_indices(coleccion):
    """Quita los índices del catálogo (lo usa benchmark para medir 'antes'). Nunca borra _id_."""
    existentes = set(coleccion.index_information())
    for nombre in NOMBRES_INDICES:
        if nombre in existentes:
            coleccion.drop_index(nombre)


def rellenar_titulo_busqueda(coleccion):
    """Completa titleSearch en documentos que no lo tienen (cargados por otros scripts).

    Solo agrega un campo derivado; no cambia ningún dato del contenido. Devuelve cuántos actualizó.
    """
    pendientes = list(coleccion.find({"titleSearch": {"$exists": False}}, {"title": 1}))
    for d in pendientes:
        coleccion.update_one({"_id": d["_id"], "titleSearch": {"$exists": False}},
                             {"$set": {"titleSearch": normalizar_texto(d.get("title", ""))}})
    return len(pendientes)


# Documentos que el validador debe rechazar (comprobación manual con --comprobar).
DOCUMENTOS_INVALIDOS = [
    ("sin campos comunes", {"_id": "validador-negativo-1", "type": "MOVIE", "title": "X"}),
    ("clasificación fuera del enum", {
        "_id": "validador-negativo-2", "type": "MOVIE", "title": "X", "synopsis": "", "releaseYear": 2020,
        "genres": ["Drama"], "productionCountries": ["CO"], "audioLanguages": ["es"], "ageRating": 15,
        "coverUrl": "https://x", "status": "DRAFT", "createdAt": None,
        "durationMinutes": 90, "directors": ["A"], "cast": [],
    }),
    ("película sin directors ni cast", {
        "_id": "validador-negativo-3", "type": "MOVIE", "title": "X", "synopsis": "", "releaseYear": 2020,
        "genres": ["Drama"], "productionCountries": ["CO"], "audioLanguages": ["es"], "ageRating": 7,
        "coverUrl": "https://x", "status": "DRAFT", "createdAt": None, "durationMinutes": 90,
    }),
    ("serie sin temporadas", {
        "_id": "validador-negativo-4", "type": "SERIES", "title": "X", "synopsis": "", "releaseYear": 2020,
        "genres": ["Drama"], "productionCountries": ["CO"], "audioLanguages": ["es"], "ageRating": 7,
        "coverUrl": "https://x", "status": "DRAFT", "createdAt": None,
    }),
]


def comprobar_validador(coleccion):
    """Intenta insertar cada documento inválido. Devuelve [(caso, rechazado: bool)]."""
    from datetime import datetime, timezone
    resultados = []
    for caso, doc in DOCUMENTOS_INVALIDOS:
        doc = dict(doc)
        if "createdAt" in doc:
            doc["createdAt"] = datetime.now(timezone.utc)
        try:
            coleccion.insert_one(doc)
        except WriteError as e:
            resultados.append((caso, e.code == 121))
            continue
        # Se aceptó por error: se quita la sonda para no dejar basura y se informa.
        coleccion.delete_one({"_id": doc["_id"]})
        resultados.append((caso, False))
    return resultados


def preparar(db):
    """Validador, índices y campos derivados. Devuelve un resumen."""
    estado = aplicar_validador(db)
    coleccion = db[COLECCION]
    indices = crear_indices(coleccion)
    rellenados = rellenar_titulo_busqueda(coleccion)
    return {"coleccion": estado, "indices": indices, "titleSearch_completados": rellenados,
            "documentos": coleccion.estimated_document_count()}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepara la colección contents.")
    parser.add_argument("--comprobar", action="store_true", help="prueba que el validador rechace documentos inválidos")
    args = parser.parse_args(argv)

    from catalog.conexion import obtener_db
    db = obtener_db()
    try:
        resumen = preparar(db)
    except OperationFailure as e:
        print(f"No se pudo preparar la colección: {e}", file=sys.stderr)
        return 1
    print(f"Colección contents {resumen['coleccion']} con validador $jsonSchema.")
    print(f"Índices: {', '.join(resumen['indices'])}.")
    print(f"titleSearch completado en {resumen['titleSearch_completados']} documentos; "
          f"documentos en la colección: {resumen['documentos']}.")
    if args.comprobar:
        fallos = 0
        for caso, rechazado in comprobar_validador(db[COLECCION]):
            print(f"  {'rechazado' if rechazado else 'ACEPTADO (error)'}: {caso}")
            fallos += 0 if rechazado else 1
        if fallos:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
