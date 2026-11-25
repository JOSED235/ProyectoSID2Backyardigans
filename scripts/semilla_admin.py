"""Crea el administrador de prueba en MongoDB (colección admins).

Correo admin@cineconecta.com, contraseña clave12345 (guardada con bcrypt).
Se puede correr varias veces: si el administrador ya existe no lo duplica.

    docker compose exec -T web sh -c "python manage.py shell < scripts/semilla_admin.py"
"""
import uuid
from datetime import datetime, timezone

import bcrypt

from cineconecta.mongo import db

# Un correo no puede repetirse entre administradores.
db.admins.create_index("email", unique=True)

email = "admin@cineconecta.com"
if db.admins.find_one({"email": email}):
    print("El administrador ya existe:", email)
else:
    db.admins.insert_one({
        "_id": str(uuid.uuid4()),
        "email": email,
        "passwordHash": bcrypt.hashpw(b"clave12345", bcrypt.gensalt(12)).decode(),
        "role": "ADMIN",
        "createdAt": datetime.now(timezone.utc),
    })
    print("Administrador creado:", email)
