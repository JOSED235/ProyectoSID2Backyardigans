"""Carga del catálogo en MongoDB (RP14, RP11).

Uso:
    python -m catalog.seed                  # 6 contenidos demo + volumen hasta 500 en total
    python -m catalog.seed --total 50000    # volumen para medir (benchmark)

- Seis contenidos demo con id fijo. Los cuatro primeros son los mismos de scripts/semilla_mongo.py
  (Samuel), con los mismos títulos, estados y clasificaciones, para que sus pruebas sigan pasando.
  Aquí se completan: la serie tiene dos temporadas y todos llevan titleSearch.
- Volumen generado con semilla fija: los tres tipos, series de 1 a 4 temporadas, 85 % publicados,
  10 % borradores y 5 % retirados. Los ids salen del generador, así que al repetir la carga se
  obtienen los mismos contenidos: los que ya existen no se tocan (nunca se borra ni se reasigna un id).
- Cada documento pasa por validation.py antes de insertarse, y el validador $jsonSchema de la
  colección lo vuelve a revisar (correr antes `python -m catalog.setup_db`).
"""
import argparse
import random
import sys
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone

from catalog import documents
from catalog.validation import exigir_valido

LOTE = 1000
ANIO_REFERENCIA = 2026
CREADO = datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc)


def _id(n):
    return f"c1000000-0000-0000-0000-{n:012d}"


def _ep(n):
    return f"e1000000-0000-0000-0000-{n:012d}"


_COMUN = {"productionCountries": ["CO"], "audioLanguages": ["es"], "subtitleLanguages": ["en"]}

# (contentId, estado, datos). Los cuatro primeros coinciden con la semilla de visualización.
DEMO = [
    (_id(1), "PUBLISHED", {
        "type": "MOVIE", "title": "El páramo infinito", "synopsis": "Expedición a los frailejones del Sumapaz.",
        "releaseYear": 2024, "genres": ["Aventura", "Drama"], **_COMUN, "ageRating": 7,
        "coverUrl": "https://via.placeholder.com/300x450?text=El+Paramo", "durationMinutes": 95,
        "directors": ["Laura Gómez"], "cast": [{"actorName": "Carlos Julio", "characterName": "Guía"}],
    }),
    (_id(2), "PUBLISHED", {
        "type": "MOVIE", "title": "Sombras en la noche", "synopsis": "Thriller psicológico en las calles de Bogotá.",
        "releaseYear": 2023, "genres": ["Suspenso", "Crimen"], **_COMUN, "ageRating": 18,
        "coverUrl": "https://via.placeholder.com/300x450?text=Sombras", "durationMinutes": 105,
        "directors": ["Mateo Rivera"], "cast": [{"actorName": "Andrés Parra"}],
    }),
    (_id(3), "PUBLISHED", {
        "type": "SERIES", "title": "La ruta del café", "synopsis": "Tres generaciones de una familia caficultora.",
        "releaseYear": 2023, "genres": ["Drama"], **_COMUN, "subtitleLanguages": ["es", "en"], "ageRating": 12,
        "coverUrl": "https://via.placeholder.com/300x450?text=Ruta+Cafe",
        "seasons": [
            {"seasonNumber": 1, "description": "La cosecha", "episodes": [
                {"episodeId": _ep(1), "episodeNumber": 1, "title": "Semilla",
                 "synopsis": "La familia recibe una oferta por la finca.", "durationMinutes": 48},
                {"episodeId": _ep(2), "episodeNumber": 2, "title": "Tostión",
                 "synopsis": "Primeros problemas en la producción.", "durationMinutes": 52},
            ]},
            {"seasonNumber": 2, "description": "La exportación", "episodes": [
                {"episodeId": _ep(3), "episodeNumber": 1, "title": "Puerto",
                 "synopsis": "El primer contenedor sale de Buenaventura.", "durationMinutes": 50},
                {"episodeId": _ep(4), "episodeNumber": 2, "title": "Aduana",
                 "synopsis": "Un lote queda retenido.", "durationMinutes": 47},
            ]},
        ],
    }),
    (_id(4), "RETIRED", {
        "type": "DOCUMENTARY", "title": "Voces del Magdalena",
        "synopsis": "Documental sobre la memoria y vida alrededor del río.", "releaseYear": 2021,
        "genres": ["Documental", "Historia"], "productionCountries": ["CO"], "audioLanguages": ["es"],
        "subtitleLanguages": [], "ageRating": 0, "coverUrl": "https://via.placeholder.com/300x450?text=Voces+Rio",
        "durationMinutes": 60, "directors": ["Simón Hernández"], "topics": ["Río", "Historia"],
    }),
    (_id(5), "PUBLISHED", {
        "type": "SERIES", "title": "Selva adentro", "synopsis": "Una bióloga y un baquiano recorren el Amazonas.",
        "releaseYear": 2025, "genres": ["Aventura", "Suspenso"], **_COMUN, "ageRating": 16,
        "coverUrl": "https://via.placeholder.com/300x450?text=Selva+Adentro",
        "seasons": [
            {"seasonNumber": n, "description": d, "episodes": [
                {"episodeId": _ep(4 + (n - 1) * 3 + k), "episodeNumber": k, "title": f"{d} {k}",
                 "synopsis": f"Capítulo {k} de la temporada {n}.", "durationMinutes": 40 + k}
                for k in (1, 2, 3)]}
            for n, d in ((1, "Leticia"), (2, "El río"), (3, "La maloca"))
        ],
    }),
    (_id(6), "PUBLISHED", {
        "type": "DOCUMENTARY", "title": "Páramos que respiran",
        "synopsis": "Cómo los páramos andinos regulan el agua de las ciudades.", "releaseYear": 2025,
        "genres": ["Documental", "Naturaleza"], **_COMUN, "ageRating": 0,
        "coverUrl": "https://via.placeholder.com/300x450?text=Paramos", "durationMinutes": 75,
        "directors": ["Simón Hernández"], "topics": ["Páramos", "Agua"], "interviewees": ["Brigitte Baptiste"],
        "participatingSources": [{"name": "Instituto Humboldt", "kind": "INSTITUCION"}],
        # RF-CAT08: atributo que no tiene ningún otro documento.
        "premios": [{"nombre": "Festival de Cine Verde", "anio": 2025}],
    }),
]

IDS_DEMO = [c for c, _, _ in DEMO]


def documento_demo(content_id, estado, datos):
    doc = documents.nuevo_contenido(datos, CREADO, content_id=content_id, conservar_ids_episodios=True)
    doc["status"] = estado
    if estado in ("PUBLISHED", "RETIRED"):
        doc["publishedAt"] = CREADO + timedelta(days=1)
    if estado == "RETIRED":
        doc["retiredAt"] = datetime(2026, 11, 1, tzinfo=timezone.utc)
    exigir_valido(doc, ANIO_REFERENCIA)
    return doc


def cargar_demo(coleccion):
    """Reemplaza los 6 demo con sus valores de referencia (mismo id: no es reutilización)."""
    for content_id, estado, datos in DEMO:
        coleccion.replace_one({"_id": content_id}, documento_demo(content_id, estado, datos), upsert=True)
    return len(DEMO)


# ---------------------------------------------------------------------- volumen

_INICIOS = ["El", "La", "Los", "Las", "Un", "Una", "Más allá de", "Después de", "Bajo", "Entre"]
_NUCLEOS = ["páramo", "río", "ciudad", "montaña", "noche", "café", "selva", "frontera", "memoria", "canción",
            "isla", "llanura", "tormenta", "camino", "jardín", "último tren", "acuarela", "colibrí",
            "árbol", "sueño", "orquídea", "cóndor", "volcán", "mar", "desierto", "silencio", "fuego", "niebla"]
_CIERRES = ["", "", "perdido", "infinito", "del sur", "escondido", "de cristal", "en llamas", "dorado",
            "olvidado", "eterno", "del norte", "salvaje", "rojo"]
_GENEROS = ["Drama", "Comedia", "Acción", "Aventura", "Suspenso", "Crimen", "Romance", "Animación",
            "Ciencia ficción", "Terror", "Historia", "Naturaleza", "Música", "Familiar"]
_PAISES = ["CO", "MX", "AR", "ES", "CL", "PE", "US", "BR", "FR"]
_IDIOMAS = ["es", "en", "pt", "fr"]
_NOMBRES = ["Laura", "Mateo", "Camila", "Andrés", "Valentina", "Santiago", "Isabela", "Julián", "Sofía", "Tomás"]
_APELLIDOS = ["Gómez", "Rivera", "Mejía", "Parra", "Hernández", "Rojas", "Castaño", "Ospina", "Vargas", "Mar"]
_TEMAS = ["Agua", "Memoria", "Migración", "Música", "Gastronomía", "Fauna", "Ciencia", "Deporte", "Arte"]


def _uuid(rng):
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def _persona(rng):
    return f"{rng.choice(_NOMBRES)} {rng.choice(_APELLIDOS)}"


def generar_volumen(cantidad, semilla=42):
    """Genera `cantidad` documentos válidos, siempre los mismos para la misma semilla."""
    rng = random.Random(semilla)
    for i in range(cantidad):
        tipo = rng.choices(("MOVIE", "SERIES", "DOCUMENTARY"), weights=(50, 30, 20))[0]
        titulo = " ".join(p for p in (rng.choice(_INICIOS), rng.choice(_NUCLEOS), rng.choice(_CIERRES)) if p)
        datos = {
            "type": tipo, "title": f"{titulo} {i + 1}"[:200],
            "synopsis": f"Historia número {i + 1} del catálogo de volumen.",
            "releaseYear": rng.randint(1950, ANIO_REFERENCIA),
            "genres": rng.sample(_GENEROS, rng.randint(1, 3)),
            "productionCountries": rng.sample(_PAISES, rng.randint(1, 2)),
            "audioLanguages": rng.sample(_IDIOMAS, rng.randint(1, 2)),
            "subtitleLanguages": rng.sample(_IDIOMAS, rng.randint(0, 3)),
            "ageRating": rng.choice((0, 7, 12, 16, 18)),
            "coverUrl": f"https://cdn.cineconecta.example/portadas/v{i + 1}.jpg",
            "seedBatch": "volumen",
        }
        if tipo == "MOVIE":
            datos |= {"durationMinutes": rng.randint(70, 180), "directors": [_persona(rng)],
                      "cast": [{"actorName": _persona(rng), "characterName": f"Personaje {k}"}
                               if rng.random() < .7 else {"actorName": _persona(rng)}
                               for k in range(1, rng.randint(2, 6))]}
        elif tipo == "DOCUMENTARY":
            datos |= {"durationMinutes": rng.randint(40, 120), "directors": [_persona(rng)],
                      "topics": rng.sample(_TEMAS, rng.randint(1, 3)),
                      "interviewees": [_persona(rng) for _ in range(rng.randint(0, 3))]}
        else:
            datos["seasons"] = [
                {"seasonNumber": n, "description": f"Temporada {n}", "episodes": [
                    {"episodeId": _uuid(rng), "episodeNumber": k, "title": f"Episodio {k}",
                     "synopsis": f"Episodio {k} de la temporada {n}.", "durationMinutes": rng.randint(20, 60)}
                    for k in range(1, rng.randint(4, 10) + 1)]}
                for n in range(1, rng.randint(1, 4) + 1)
            ]
        creado = CREADO - timedelta(days=rng.randint(0, 900))
        doc = documents.nuevo_contenido(datos, creado, content_id=_uuid(rng), conservar_ids_episodios=True)
        estado = rng.choices(("PUBLISHED", "DRAFT", "RETIRED"), weights=(85, 10, 5))[0]
        doc["status"] = estado
        if estado != "DRAFT":
            doc["publishedAt"] = creado + timedelta(days=1)
        if estado == "RETIRED":
            doc["retiredAt"] = creado + timedelta(days=30)
        exigir_valido(doc, ANIO_REFERENCIA)
        yield doc


def cargar_volumen(coleccion, cantidad, semilla=42):
    """Inserta por lotes los que faltan. Devuelve (insertados, ya_existían)."""
    insertados = existentes = 0
    lote = []

    def vaciar():
        nonlocal insertados, existentes
        ya = {d["_id"] for d in coleccion.find({"_id": {"$in": [x["_id"] for x in lote]}}, {"_id": 1})}
        nuevos = [x for x in lote if x["_id"] not in ya]
        if nuevos:
            coleccion.insert_many(nuevos, ordered=False)
        insertados += len(nuevos)
        existentes += len(ya)
        lote.clear()

    for doc in generar_volumen(cantidad, semilla):
        lote.append(doc)
        if len(lote) >= LOTE:
            vaciar()
    if lote:
        vaciar()
    return insertados, existentes


def cargar(coleccion, total, semilla=42):
    demo = cargar_demo(coleccion)
    insertados, existentes = cargar_volumen(coleccion, max(total - demo, 0), semilla)
    return {"demo": demo, "insertados": insertados, "existentes": existentes}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Carga el catálogo de prueba en contents.")
    parser.add_argument("--total", type=int, default=500, help="contenidos en total, incluidos los 6 demo")
    parser.add_argument("--semilla", type=int, default=42)
    args = parser.parse_args(argv)

    from catalog.conexion import coleccion_contents
    coleccion = coleccion_contents()
    r = cargar(coleccion, args.total, args.semilla)
    print(f"Demo: {r['demo']} (ids fijos). Volumen: {r['insertados']} insertados, {r['existentes']} ya existían.")
    por_tipo = Counter(d["type"] for d in coleccion.find({}, {"type": 1}))
    por_estado = Counter(d["status"] for d in coleccion.find({}, {"status": 1}))
    print(f"Documentos en contents: {sum(por_tipo.values())}. Por tipo: {dict(por_tipo)}. Por estado: {dict(por_estado)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
