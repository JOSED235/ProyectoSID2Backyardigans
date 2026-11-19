"""Semilla de datos iniciales en MongoDB para CineConecta.

Inserta contenidos de prueba respetando el esquema de docs/modelo-de-datos.md:
- Película familiar (ageRating 7, PUBLISHED)
- Película para adultos (ageRating 18, PUBLISHED)
- Serie con temporadas y episodios (ageRating 12, PUBLISHED)
- Contenido retirado del catálogo (status RETIRED)

Crea además los índices requeridos para my_list y sesiones históricas de
cuentas que cambiaron de plan (ana: Básico a Estándar; diego: Básico a Premium),
para que el informe de consumo muestre el plan vigente al iniciar cada sesión.
"""
from datetime import datetime, timedelta, timezone
from django.db import connection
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


# (correo, perfil, contenido, episodio, tipo, duración en segundos) por cuenta que cambió de plan.
SESIONES_HISTORICAS = [
    ("ana@prueba.com", "Ana", "c1000000-0000-0000-0000-000000000001", None, "MOVIE", 95 * 60),
    ("diego@prueba.com", "Diego", "c1000000-0000-0000-0000-000000000003",
     "e1000000-0000-0000-0000-000000000001", "SERIES", 48 * 60),
]


def cargar_sesiones_historicas():
    """Una sesión terminada dentro de cada suscripción ya iniciada de la cuenta.

    Las fechas salen de PostgreSQL porque 02_datos.sql las calcula desde el momento de la carga.
    Los _id son fijos: volver a ejecutar reemplaza las mismas sesiones. No toca viewing_progress.
    """
    ahora = datetime.now(timezone.utc)
    cargadas = 0
    for correo, perfil, contenido, episodio, tipo, duracion in SESIONES_HISTORICAS:
        with connection.cursor() as cur:
            cur.execute(
                """SELECT a.accountId, p.profileId, s.subscriptionId, s.planId, s.startsAt
                   FROM accounts a
                   JOIN profiles p ON p.accountId = a.accountId AND p.name = %s
                   JOIN subscriptions s ON s.accountId = a.accountId
                   WHERE a.email = %s AND s.startsAt < %s
                   ORDER BY s.startsAt""",
                [perfil, correo, ahora.replace(tzinfo=None)],
            )
            filas = cur.fetchall()
        for account_id, profile_id, subscription_id, plan_id, inicio_subs in filas:
            # Tres días después del inicio de la suscripción, sin pasar de una hora antes de ahora.
            inicio = min(inicio_subs.replace(tzinfo=timezone.utc) + timedelta(days=3), ahora - timedelta(hours=1))
            visto = duracion // 2 if plan_id == 1 else duracion
            fin = inicio + timedelta(seconds=visto)
            db.viewing_sessions.replace_one(
                {"_id": f"historica-{subscription_id}"},
                {
                    "profileId": profile_id,
                    "accountId": account_id,
                    "contentId": contenido,
                    "episodeId": episodio,
                    "contentType": tipo,
                    "subscriptionIdAtStart": subscription_id,
                    "planIdAtStart": plan_id,
                    "startedAt": inicio,
                    "endedAt": fin,
                    "state": "ENDED",
                    "lastEventAt": fin,
                    "watchedSeconds": visto,
                    "lastPositionSeconds": visto,
                    "durationSeconds": duracion,
                    "completed": visto >= duracion,
                },
                upsert=True,
            )
            cargadas += 1
    print(f"Sesiones históricas con cambio de plan: {cargadas}.")


cargar()
cargar_sesiones_historicas()
