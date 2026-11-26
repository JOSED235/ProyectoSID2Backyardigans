#!/bin/sh
# Ejecuta 07_usuario_app.sql con el usuario y la contraseña del .env.
# Docker lo corre solo en el primer arranque (después de 01 y 02). Para una base ya creada:
#   docker compose exec postgres sh /sql/07_usuario_app.sh
set -e
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
     -v app_user="$PG_APP_USER" -v app_password="$PG_APP_PASSWORD" \
     -f /sql/07_usuario_app.sql
