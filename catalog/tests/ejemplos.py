"""Documentos de ejemplo válidos, uno por tipo, para las pruebas."""
import copy
from datetime import datetime, timezone

AHORA = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)

_COMUNES = {
    "synopsis": "Sinopsis de prueba.",
    "releaseYear": 2024,
    "genres": ["Drama"],
    "productionCountries": ["CO"],
    "audioLanguages": ["es"],
    "subtitleLanguages": ["en"],
    "ageRating": 12,
    "coverUrl": "https://cdn.cineconecta.example/portada.jpg",
    "status": "DRAFT",
    "createdAt": AHORA,
}

PELICULA = {
    "_id": "11111111-1111-4111-8111-111111111111", "type": "MOVIE", "title": "El páramo infinito",
    **_COMUNES, "durationMinutes": 95, "directors": ["Laura Gómez"],
    "cast": [{"actorName": "Carlos Julio", "characterName": "Guía"}, {"actorName": "Marcela Mar"}],
}

SERIE = {
    "_id": "22222222-2222-4222-8222-222222222222", "type": "SERIES", "title": "La ruta del café",
    **_COMUNES,
    "seasons": [
        {"seasonNumber": 1, "description": "La cosecha", "episodes": [
            {"episodeId": "33333333-3333-4333-8333-333333333331", "episodeNumber": 1, "title": "Semilla",
             "synopsis": "Inicio.", "durationMinutes": 48},
            {"episodeId": "33333333-3333-4333-8333-333333333332", "episodeNumber": 2, "title": "Tostión",
             "synopsis": "Problemas.", "durationMinutes": 52},
        ]},
        {"seasonNumber": 2, "description": "La exportación", "episodes": [
            {"episodeId": "33333333-3333-4333-8333-333333333333", "episodeNumber": 1, "title": "Puerto",
             "synopsis": "Viaje.", "durationMinutes": 50},
        ]},
    ],
}

DOCUMENTAL = {
    "_id": "44444444-4444-4444-8444-444444444444", "type": "DOCUMENTARY", "title": "Voces del Magdalena",
    **_COMUNES, "durationMinutes": 75, "directors": ["Simón Hernández"], "topics": ["Río", "Memoria"],
    "interviewees": ["Pescadora de Honda"],
    "participatingSources": [{"name": "Instituto Humboldt", "kind": "INSTITUCION"}],
}


def copia(doc):
    return copy.deepcopy(doc)
