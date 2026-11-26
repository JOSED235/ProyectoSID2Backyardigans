# Imagen de la aplicación Django para desarrollo. Se usa desde docker-compose.yml.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
COPY catalog/requirements-dev.txt catalog/
# Incluye mongomock para las pruebas del catálogo (catalog/tests).
RUN pip install --no-cache-dir -r catalog/requirements-dev.txt
COPY . .

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
