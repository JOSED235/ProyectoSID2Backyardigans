"""Acceso a MongoDB para el catálogo.

Dentro de Django usa la misma conexión del proyecto (`cineconecta.mongo`), para que el
catálogo y la actividad de visualización lean la misma colección `contents`.
Fuera de Django (scripts `python -m catalog.setup_db`, `seed`, `benchmark`) lee
`MONGO_URI` y `MONGO_DB` del entorno o del `.env` de la raíz del repositorio.
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def obtener_db():
    """Devuelve la base de MongoDB configurada. Falla con un mensaje claro si falta la URI."""
    if os.environ.get("DJANGO_SETTINGS_MODULE"):
        try:
            from cineconecta.mongo import db
            return db
        except Exception:  # settings incompletos: se usa la conexión directa
            pass

    from dotenv import load_dotenv
    from pymongo import MongoClient

    load_dotenv(RAIZ / ".env")
    uri = os.environ.get("MONGO_URI", "").strip()
    if not uri:
        raise RuntimeError(
            "Falta MONGO_URI en el .env. Copie .env.example como .env y escriba la URI de MongoDB."
        )
    cliente = MongoClient(uri, serverSelectionTimeoutMS=5000)
    return cliente[os.environ.get("MONGO_DB", "cineconecta") or "cineconecta"]


def coleccion_contents(db=None):
    return (db if db is not None else obtener_db())["contents"]
