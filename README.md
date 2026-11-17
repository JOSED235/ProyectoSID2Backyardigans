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

Copiar `.env.example` como `.env` y llenar los valores:

- `DJANGO_SECRET_KEY`: generar una con `python -c "import secrets; print(secrets.token_urlsafe(50))"`.
- `PG_USER` y `PG_PASSWORD`: el usuario y la contraseña de su PostgreSQL local.
- `MONGO_URI`: déjelo como está si MongoDB corre en su equipo sin usuario.

Crear la base en PostgreSQL (desde psql o pgAdmin):

```sql
CREATE DATABASE cineconecta;
```

## Ejecución

Cada vez que vaya a trabajar, desde la carpeta del proyecto:

```bash
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver
```

`pip install` solo hace falta cuando alguien agregó una librería nueva a `requirements.txt`. La aplicación queda en http://localhost:8000. No hace falta correr `migrate`.

## Probar el login sin el script de las tablas

Mientras no esté el script que crea las tablas, el login se puede probar con una base aparte, para no ensuciar `cineconecta`. En pgAdmin, crear la base:

```sql
CREATE DATABASE cineconecta_prueba;
```

Conectado a `cineconecta_prueba`, crear la tabla y una cuenta de prueba (correo `ana@prueba.com`, contraseña `clave12345`):

```sql
CREATE TABLE accounts (
  accountId SERIAL PRIMARY KEY,
  fullName VARCHAR(150) NOT NULL,
  email VARCHAR(254) NOT NULL,
  passwordHash VARCHAR(255) NOT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT now()
);

INSERT INTO accounts (fullName, email, passwordHash)
VALUES ('Ana Prueba', 'ana@prueba.com',
        '$2b$12$dpxczZMLvVioTnJOWo7.x.MHMZfvMRYney1/HKkBXaY9HOmnmVAK.');
```

En el `.env` cambiar `PG_DB=cineconecta_prueba`, correr el servidor y entrar a http://localhost:8000/cuenta/login/. Al terminar, volver a poner `PG_DB=cineconecta`.

Para probar:

| Qué escribir | Qué debe pasar |
|---|---|
| `ana@prueba.com` y una contraseña equivocada | "Credenciales inválidas" |
| Un correo que no existe | "Credenciales inválidas" |
| `ana@prueba.com` y `clave12345` | Vuelve al inicio con "Hola, Ana Prueba" |
| Botón "Cerrar sesión" | Vuelve a mostrar "Iniciar sesión" |

## Uso de las bases en el código

PostgreSQL se usa con la conexión normal de Django:

```python
from django.db import connection

with connection.cursor() as cur:
    cur.execute("SELECT name, price FROM plans")
    planes = cur.fetchall()
```

MongoDB se usa con PyMongo desde `cineconecta/mongo.py`:

```python
from cineconecta.mongo import db

contenido = db.contents.find_one({"_id": content_id})
```

## Avances

Cada uno agrega aquí lo que va terminando.

**16/11/2026 - Juli: esqueleto del proyecto**

- Proyecto Django 5.2 con Python 3.12 y una app vacía por módulo: `accounts`, `subscriptions`, `catalog` y `viewing`.
- Conexión a PostgreSQL y MongoDB con las credenciales en `.env`, que no se sube a git (RNF16).
- No se usan el sistema de usuarios ni el panel de administración de Django. Las cuentas van en las tablas del anexo y los administradores en MongoDB, así que Django no crea tablas propias.
- Página de inicio en `templates/home.html`.

**16/11/2026 - Juli: login de clientes (RF-CUE04)**

- `/cuenta/login/` busca la cuenta por correo en `accounts` y compara la contraseña con `bcrypt.checkpw`.
- Si el correo no existe o la contraseña está mal, el mensaje es el mismo: "Credenciales inválidas".
- La sesión guarda `account_id` en una cookie firmada y HttpOnly. `/cuenta/logout/` la borra.
- Las consultas usan los nombres de columna sin comillas (`accountId`), así que el script de las tablas no debe ponerles comillas.
- Pendiente: registro, perfiles, login de administradores y usuarios de base de datos con privilegios mínimos (RNF17).
