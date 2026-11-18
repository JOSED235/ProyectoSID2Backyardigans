"""Semilla de datos iniciales en MongoDB para CineConecta.

Inserta contenidos de prueba respetando el esquema de docs/modelo-de-datos.md:
- Película familiar (ageRating 7, PUBLISHED)
- Película para adultos (ageRating 18, PUBLISHED)
- Serie con temporadas y episodios (ageRating 12, PUBLISHED)
- Contenido retirado del catálogo (status RETIRED)

Crea además los índices requeridos para my_list.
"""
from datetime import datetime, timezone
from cineconecta.mongo import db

CONTENIDOS_PRUEBA = [
    {
        "_id": "c1000000-0000-0000-0000-000000000001",
        "type": "MOVIE",
        "title": "El páramo infinito",
        "synopsis": "Expedición a los frailejones del Sumapaz.",
        "releaseYear": 2024,
        "genres": ["Aventura", "Drama"],
        "productionCountries": ["CO"],
        "audioLanguages": ["es"],
        "subtitleLanguages": ["en"],
        "ageRating": 7,
        "coverUrl": "https://via.placeholder.com/300x450?text=El+Paramo",
        "status": "PUBLISHED",
        "durationMinutes": 95,
        "directors": ["Laura Gómez"],
        "cast": [{"actorName": "Carlos Julio", "characterName": "Guía"}],
        "createdAt": datetime(2026, 10, 1, 12, 0, tzinfo=timezone.utc),
        "publishedAt": datetime(2026, 10, 2, 12, 0, tzinfo=timezone.utc),
    },
    {
        "_id": "c1000000-0000-0000-0000-000000000002",
        "type": "MOVIE",
        "title": "Sombras en la noche",
        "synopsis": "Thriller psicológico en las calles de Bogotá.",
        "releaseYear": 2023,
        "genres": ["Suspenso", "Crimen"],
        "productionCountries": ["CO"],
        "audioLanguages": ["es"],
        "subtitleLanguages": ["en"],
        "ageRating": 18,
        "coverUrl": "https://via.placeholder.com/300x450?text=Sombras",
        "status": "PUBLISHED",
        "durationMinutes": 105,
        "directors": ["Mateo Rivera"],
        "cast": [{"actorName": "Andrés Parra"}],
        "createdAt": datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc),
        "publishedAt": datetime(2026, 10, 6, 12, 0, tzinfo=timezone.utc),
    },
    {
        "_id": "c1000000-0000-0000-0000-000000000003",
        "type": "SERIES",
        "title": "La ruta del café",
        "synopsis": "Tres generaciones de una familia caficultora.",
        "releaseYear": 2023,
        "genres": ["Drama"],
        "productionCountries": ["CO"],
        "audioLanguages": ["es"],
        "subtitleLanguages": ["es", "en"],
        "ageRating": 12,
        "coverUrl": "https://via.placeholder.com/300x450?text=Ruta+Cafe",
        "status": "PUBLISHED",
        "createdAt": datetime(2026, 10, 1, 15, 0, tzinfo=timezone.utc),
        "publishedAt": datetime(2026, 10, 2, 15, 0, tzinfo=timezone.utc),
        "seasons": [
            {
                "seasonNumber": 1,
                "description": "La cosecha",
                "episodes": [
                    {
                        "episodeId": "e1000000-0000-0000-0000-000000000001",
                        "episodeNumber": 1,
                        "title": "Semilla",
                        "synopsis": "La familia recibe una oferta por la finca.",
                        "durationMinutes": 48,
                    },
                    {
                        "episodeId": "e1000000-0000-0000-0000-000000000002",
                        "episodeNumber": 2,
                        "title": "Tostión",
                        "synopsis": "Primeros problemas en la producción.",
                        "durationMinutes": 52,
                    },
                ],
            }
        ],
    },
    {
        "_id": "c1000000-0000-0000-0000-000000000004",
        "type": "DOCUMENTARY",
        "title": "Voces del Magdalena",
        "synopsis": "Documental sobre la memoria y vida alrededor del río.",
        "releaseYear": 2021,
        "genres": ["Documental", "Historia"],
        "productionCountries": ["CO"],
        "audioLanguages": ["es"],
        "subtitleLanguages": [],
        "ageRating": 0,
        "coverUrl": "https://via.placeholder.com/300x450?text=Voces+Rio",
        "status": "RETIRED",
        "durationMinutes": 60,
        "directors": ["Simón Hernández"],
        "topics": ["Río", "Historia"],
        "createdAt": datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc),
        "publishedAt": datetime(2026, 9, 2, 10, 0, tzinfo=timezone.utc),
        "retiredAt": datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc),
    },
]

def cargar():
    # Índice único en my_list (profileId, contentId)
    db.my_list.create_index([("profileId", 1), ("contentId", 1)], unique=True)
    print("Índice único en my_list asegurado.")

    insertados = 0
    actualizados = 0
    for c in CONTENIDOS_PRUEBA:
        # Solo inserta si no existe, para no sobrescribir datos de otros compañeros
        existente = db.contents.find_one({"_id": c["_id"]})
        if not existente:
            db.contents.insert_one(c)
            insertados += 1
        else:
            actualizados += 1

    print(f"Catálogo en MongoDB listo: {insertados} creados, {actualizados} actualizados.")

cargar()
