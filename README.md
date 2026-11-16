# CineConecta

Aplicación web con Django, PostgreSQL y MongoDB.

## Estructura

| Carpeta | Contenido | Responsable |
|---|---|---|
| `cineconecta/` | Configuración del proyecto y conexión a MongoDB | |
| `accounts/` | Cuentas, perfiles y administradores | Juli |
| `subscriptions/` | Planes, suscripciones, pagos e informe de ingresos | Jose David |
| `catalog/` | Catálogo y búsqueda | Ivan |
| `viewing/` | Mi lista, reproducción e informe de consumo | Samuel |
| `templates/` | Plantillas HTML | |
| `docs/` | Enunciado, requerimientos y modelo de datos | |

## Requisitos

- Python 3.12
- PostgreSQL
- MongoDB

## Instalación

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Copiar `.env.example` como `.env` y llenar los valores.

## Ejecución

```bash
python manage.py runserver
```

La aplicación queda en http://localhost:8000.
