# CineConecta

Aplicación web con Django, PostgreSQL y MongoDB.

## Estructura

| Carpeta | Contenido | Responsable |
|---|---|---|
| `cineconecta/` | Configuración del proyecto y conexión a MongoDB | |
| `accounts/` | Cuentas, perfiles y administradores | Juli |
| `subscriptions/` | Planes, suscripciones, pagos e informe de ingresos | Jose David |
| `catalog/` | Catálogo y búsqueda en MongoDB (ver "Catálogo en MongoDB") | Ivan |
| `viewing/` | Mi lista, reproducción, Continuar viendo, conciliación y cierre por inactividad | Samuel |
| `reports/` | Informe de consumo por plan y tipo de contenido | Samuel |
| `sql/postgres/` | Scripts de creación, carga, casos inválidos, índices y catálogo de la base relacional | Jose David |
| `scripts/` | Semillas de MongoDB, validadores de las colecciones de visualización y pruebas por HTTP | |
| `templates/` | Plantillas HTML; todas extienden `base.html` | Jose David |
| `static/` | CSS (`css/app.css`) y fuentes autoalojadas de la interfaz (ver `docs/DESIGN.md`) | Jose David |
| `docs/` | Enunciado, requerimientos, entrega previa, modelo de datos y evidencias (ver "Entregables") | |

## Entregables

| Lo que pide la entrega | Dónde está |
|---|---|
| Entrega previa (justificación de MongoDB, modelo documental, catálogo relacional, reflexión sobre IA) | `docs/entrega-previa.md` (versión entregada el 25/11/2026) |
| Requerimientos funcionales y no funcionales | `docs/Especificación de requerimientos SID2.docx` (entradas y salidas) y `docs/requerimientos-implementados.md` (estado y evidencia de cada uno) |
| Código e instrucciones de ejecución | Este README ("Opción A" con Docker) |
| Scripts de creación y carga de la base relacional | `sql/postgres/01_esquema.sql` a `04_casos_invalidos.sql` |
| Carga de MongoDB | `catalog/setup_db.py`, `catalog/seed.py`, `scripts/semilla_admin.py`, `scripts/semilla_mongo.py`, `scripts/aplicar_validadores_mongo.py` (todos en el servicio `semillas`) |
| Justificación de persistencia | `docs/justificacion_mongodb.md`, `docs/modelo-de-datos.md` (secciones 1, 3 y 5) |
| Justificación de integración (identificadores, referencias, datos duplicados, fallos) | `docs/modelo-de-datos.md` (sección 4) y `docs/manejo-fallos-rnf08.md` |
| Justificación de índices | `docs/catalogo-objetos-relacional.md` (PostgreSQL), `docs/modelo_documental.md` y `docs/modelo-de-datos.md` (MongoDB) |
| Evidencias de optimización (datos, planes y mediciones) | `docs/comparacion-indices-postgres.md` (120 009 pagos) y `docs/resultados_mongodb.md` (50 000 contenidos) |
| Guion de la demostración | `docs/presentacion/guion-sustentacion.md` |
| Diapositivas y guion de exposición por integrante | `docs/presentacion/` (`CineConecta-sustentacion.pptx`, `guion-exposicion.md`) |

## Opción A: todo en Docker (recomendada)

Solo hace falta Docker Desktop. No hay que instalar Python, PostgreSQL ni MongoDB.

1. Copiar `.env.example` como `.env` y llenar `DJANGO_SECRET_KEY` (cualquier texto largo y aleatorio), `PG_USER` y `PG_PASSWORD` (los que quiera: Docker crea ese usuario) y las contraseñas `PG_APP_PASSWORD`, `MONGO_ROOT_PASSWORD` y `MONGO_APP_PASSWORD` (solo letras y números). En `MONGO_URI` poner la misma `MONGO_APP_PASSWORD`.
2. Si ya tiene un PostgreSQL local en el 5432, poner `PG_PORT=5433`. Si el 8000 está ocupado, poner `WEB_PORT=8001`.
3. Con Docker Desktop abierto, desde la carpeta del proyecto:

```bash
docker compose up -d --build
```

Levanta `postgres` (PostgreSQL 18), `mongo` (MongoDB 8), `web` (Django), `viewing-cleanup`, que cada 5 minutos cierra las reproducciones sin actividad (RNF08), y `semillas`, que carga MongoDB y termina. La aplicación queda en http://localhost:8000 (o el `WEB_PORT`) y se recarga sola al guardar el código. El primer arranque crea las tablas, carga los datos de prueba de PostgreSQL (`01` y `02`) y crea los usuarios de la aplicación en las dos bases (RNF17).

`semillas` corre en cada `up` y no duplica datos: validador e índices de `contents` (`catalog.setup_db`), el administrador `admin@cineconecta.com` / `clave12345` (`semilla_admin.py`), los contenidos demo y las sesiones históricas (`semilla_mongo.py`), los validadores `$jsonSchema` de `my_list`, `viewing_sessions` y `viewing_progress` (`aplicar_validadores_mongo.py`) y 500 contenidos de volumen (`catalog.seed --total 500`). Al terminar, `docker compose ps -a` lo muestra como `Exited (0)`. Si falla: `docker compose logs semillas`. La imagen incluye `mongomock`, así que las pruebas del catálogo corren con `docker compose exec web python -m unittest discover -s catalog/tests -t .`.

| Para | Comando |
|---|---|
| Ver los registros de Django | `docker compose logs -f web` |
| Ver los cierres por inactividad | `docker compose logs -f viewing-cleanup` |
| Volver a cargar MongoDB | `docker compose up semillas` |
| Correr un comando de Django | `docker compose exec web python manage.py <comando>` |
| Ejecutar un script SQL | `docker compose exec postgres psql -U postgres -d cineconecta -f /sql/03_volumen.sql` |
| Abrir psql | `docker compose exec postgres psql -U postgres -d cineconecta` |
| Abrir mongosh | `docker compose exec mongo mongosh -u root -p <MONGO_ROOT_PASSWORD> --authenticationDatabase admin cineconecta` |
| Detener sin borrar datos | `docker compose stop` |
| Empezar de cero (borra los datos) | `docker compose down -v` y luego `docker compose up -d --build` |
| Reconstruir tras cambiar `requirements.txt` | `docker compose up -d --build` |

En Git Bash, anteponer `MSYS_NO_PATHCONV=1` a los comandos con rutas `/sql/...` para que no las cambie. Cambie `postgres` por su `PG_USER` si usa otro.

Dentro de Docker la aplicación se conecta a las bases por el nombre del servicio (`postgres`, `mongo`). `docker-compose.yml` reemplaza `PG_HOST`, `PG_PORT` y `MONGO_URI` del `.env` solo para el contenedor `web`. Desde el equipo (pgAdmin, Compass o el venv) se usan `localhost`, el `PG_PORT` y el 27017. En Compass, conectarse con el `MONGO_URI` del `.env`.

## Opción B: en el equipo

Requisitos: Python 3.12, PostgreSQL y MongoDB. Si quiere, las bases pueden seguir en Docker (`docker compose up -d postgres mongo`) y Django en el venv.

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

Crear las tablas y cargar los datos de prueba con los scripts de `sql/postgres/`, en orden (desde la carpeta del proyecto):

```bash
psql -U postgres -d cineconecta -f sql/postgres/01_esquema.sql
psql -U postgres -d cineconecta -f sql/postgres/02_datos.sql
```

Crear el usuario de la aplicación (RNF17), con la misma contraseña que `PG_APP_PASSWORD` del `.env`:

```bash
psql -U postgres -d cineconecta -v app_user=cineconecta_app -v app_password=SU_CONTRASEÑA -f sql/postgres/07_usuario_app.sql
```

| Script | Qué hace |
|---|---|
| `01_esquema.sql` | Crea las tablas del anexo con sus restricciones e índices. **Borra las tablas si ya existen.** |
| `02_datos.sql` | Planes y cinco cuentas de prueba (contraseña `clave12345`). |
| `03_volumen.sql` | Opcional: 20 000 cuentas y 120 000 suscripciones y pagos para medir índices. |
| `04_casos_invalidos.sql` | Intenta 10 inserciones inválidas y muestra el error de cada una. No deja cambios. |
| `05_indices_antes_despues.sql` | Después de `03`: plan de ejecución y tiempo del informe de ingresos sin y con `ix_payments_paidat` (RNF09). No deja cambios. |
| `06_catalogo.sql` | Lista columnas, restricciones, índices, extensiones, vistas y rutinas desde el diccionario de PostgreSQL (RP16). |

Cuentas de prueba:

| Correo | Situación |
|---|---|
| `ana@prueba.com` | Suscripción vigente (Estándar) e historial de dos vencidas. 2 perfiles activos y 1 inactivo. |
| `bruno@prueba.com` | Solo una suscripción vencida. |
| `carla@prueba.com` | Sin suscripciones ni perfiles. |
| `diego@prueba.com` | Vigente (Premium) con los 5 perfiles del plan ocupados. |
| `elena@prueba.com` | Vencida, con 4 perfiles activos: Básico y Estándar se rechazan. |

Si `psql` no se reconoce, usar la ruta completa, por ejemplo `"C:\Program Files\PostgreSQL\18\bin\psql.exe"`.

## Ejecución

Cada vez que vaya a trabajar, desde la carpeta del proyecto:

```bash
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver
```

`pip install` solo hace falta cuando alguien agregó una librería nueva a `requirements.txt`. La aplicación queda en http://localhost:8000. No hace falta correr `migrate`.

## Probar el login

Con los datos de prueba cargados, entrar a http://localhost:8000/cuenta/login/.

Para probar:

| Qué escribir | Qué debe pasar |
|---|---|
| `ana@prueba.com` y una contraseña equivocada | "Credenciales inválidas" |
| Un correo que no existe | "Credenciales inválidas" |
| `ana@prueba.com` y `clave12345` | Vuelve al inicio con "Hola, Ana Prueba" |
| Botón "Cerrar sesión" | Vuelve a mostrar "Iniciar sesión" |

## Probar el registro

Entrar a http://localhost:8000/cuenta/registro/ (o "Crear cuenta" en el inicio):

| Qué escribir | Qué debe pasar |
|---|---|
| Contraseña de menos de 8 caracteres o correo mal escrito | Mensaje de error (400) |
| `ANA@prueba.com` como correo | "El correo ya está registrado" (409) |
| Datos nuevos y válidos | Crea la cuenta, inicia sesión y vuelve al inicio con "Hola, nombre" |

La cuenta nueva no tiene suscripción, así que para crear perfiles primero hay que contratar un plan. Prueba automática (borra al final la cuenta que crea):

```bash
docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_registro.py"
```

## Probar los usuarios de base de datos (RNF17)

La aplicación se conecta con `cineconecta_app` en las dos bases, no con el dueño:

| Base | Puede | No puede |
|---|---|---|
| PostgreSQL | Leer las cinco tablas; insertar en `accounts`, `profiles`, `subscriptions` y `payments`; actualizar `accounts` (para el bloqueo `FOR UPDATE`) y `profiles` | Borrar filas, cambiar `plans`, `subscriptions` o `payments`, crear, alterar o borrar tablas, crear usuarios |
| MongoDB | Leer, insertar, actualizar y borrar documentos; crear colecciones e índices | Borrar colecciones o índices, cambiar validadores (`collMod`), administrar usuarios. Sin usuario no se puede ni leer |

Para comprobarlo en psql: `SET ROLE cineconecta_app;` y luego, por ejemplo, `DROP TABLE payments;` debe responder `must be owner of table payments`.

Los scripts de carga y configuración que cambian la estructura se corren con el usuario dueño, no con el de la aplicación. El servicio `semillas` ya entra a MongoDB como `root`; para correr a mano uno de esos scripts (validador del catálogo, volumen de 50 000 o medición de índices, que borra y crea índices) se usa ese mismo servicio:

```bash
docker compose run --rm semillas python -m catalog.setup_db --comprobar
docker compose run --rm semillas python -m catalog.seed --total 50000
docker compose run --rm semillas python -m catalog.benchmark --repeticiones 15
```

## Probar el historial de suscripciones y pagos

Entrar como `ana@prueba.com` y abrir "Historial de suscripciones y pagos" en el inicio (http://localhost:8000/cuenta/historial/). Deben salir tres suscripciones, de la más reciente a la más antigua: Estándar vigente, Estándar vencida y Básico vencida, cada una con su pago. `carla@prueba.com` ve "No tiene suscripciones". Prueba automática (no cambia datos):

```bash
docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_historial.py"
```

## Probar el login de administradores

Primero crear el administrador de prueba en MongoDB (se puede repetir, no lo duplica):

```bash
docker compose exec -T web sh -c "python manage.py shell < scripts/semilla_admin.py"
```

Entrar a http://localhost:8000/cuenta/admin/login/:

| Qué escribir | Qué debe pasar |
|---|---|
| `admin@cineconecta.com` y una contraseña equivocada | "Credenciales inválidas" |
| `ana@prueba.com` y `clave12345` (es cliente, no administrador) | "Credenciales inválidas" |
| `admin@cineconecta.com` y `clave12345` | Vuelve al inicio con los enlaces a los dos informes |
| Abrir `/suscripcion/informes/ingresos/` o `/reportes/consumo/` como cliente o sin sesión | 403 |

## Probar perfiles

Entrar como `ana@prueba.com` (plan Estándar: máximo 3 perfiles, tiene 2 activos) y abrir http://localhost:8000/cuenta/perfiles/:

| Qué hacer | Qué debe pasar |
|---|---|
| Ver la lista | Aparecen Ana y Niños. Tomás no, porque está inactivo |
| Crear un perfil llamado `niños` | "Ya existe un perfil con ese nombre en la cuenta" |
| Crear un perfil con otro nombre | Se crea (ahora tiene 3 de 3) |
| Crear otro más | "Su plan permite 3 perfiles activos y ya tiene 3" |
| Seleccionar un perfil | El inicio muestra "Perfil: nombre". Mi lista y la reproducción usan ese perfil |
| Editar nombre o clasificación | Se guarda. Con un nombre repetido da el mismo error de arriba |
| Desactivar | Desaparece de la lista; la fila sigue en la base con `isActive = '0'` |
| Entrar como `carla@prueba.com` y crear un perfil | "Se requiere una suscripción vigente" |

Prueba automática, incluidas dos creaciones simultáneas con un solo cupo (RNF15). Borra al final los perfiles que crea:

```bash
docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_perfiles.py"
```

## Probar suscripciones, pagos e informe de ingresos

Con Docker (con el venv, quitar `docker compose exec web`). Las pruebas que contratan dejan suscripciones vigentes: para repetirlas, empezar de cero con `docker compose down -v` y `docker compose up -d --build`.

| Qué | Comando o paso | Qué debe pasar |
|---|---|---|
| Contratar en pantalla | Entrar con `elena@prueba.com` a `/suscripcion/planes/` | Básico y Estándar se rechazan (sobran perfiles); con pago rechazado no se registra nada; Premium se acepta; un segundo intento se rechaza por suscripción vigente |
| Prueba automática de lo anterior y del informe | `docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_suscripciones.py"` | Termina con `OK: todas las comprobaciones pasaron.` |
| Dos contrataciones simultáneas (RNF05) | `docker compose exec web python manage.py demo_contratacion concurrencia --email carla@prueba.com` | Una solicitud crea la suscripción y la otra espera el bloqueo y se rechaza; queda 1 suscripción con 1 pago |
| Fallo antes del commit (RNF04) | `docker compose exec web python manage.py demo_contratacion fallo --email bruno@prueba.com` | Inserta suscripción y pago, falla y no queda nada |
| Restricciones de la base | `docker compose exec postgres psql -U postgres -d cineconecta -f /sql/04_casos_invalidos.sql` | 10 errores, cada uno con la restricción indicada |
| Índice antes y después (RNF09) | Ejecutar `/sql/03_volumen.sql` y luego `/sql/05_indices_antes_despues.sql` | `Seq Scan` sin el índice, `Bitmap Index Scan on ix_payments_paidat` con él |
| Informe de ingresos | `/suscripcion/informes/ingresos/?desde=AAAA-MM-DD&hasta=AAAA-MM-DD` | Tabla por plan con total general y enlace a CSV. Exige sesión de administrador: un cliente o un visitante recibe 403 |

Documentos de esta parte: `docs/catalogo-objetos-relacional.md` (RP16) y `docs/comparacion-indices-postgres.md` (RNF09, RP19).

## Catálogo en MongoDB (Ivan)

Módulo `catalog/`. La lógica (`schema.py`, `validation.py`, `documents.py`, `services.py`) no depende de Django y se prueba sin MongoDB; las vistas solo leen la sesión y PostgreSQL y llaman al servicio.

Los scripts usan `MONGO_URI` y `MONGO_DB` del `.env`; con Docker se usa el `mongo` del `docker-compose.yml`. Para usar MongoDB Atlas, la URI va **solo en el `.env`**. Probado contra MongoDB 8 en Docker el 2026-11-26: `setup_db --comprobar`, `seed --total 50000` y `benchmark` (resultados en `docs/resultados_mongodb.md`).

| Paso | Comando (con Docker anteponer `docker compose exec web`) | Resultado esperado |
|---|---|---|
| Pruebas (sin MongoDB) | `.venv\Scripts\python.exe -m pip install -r catalog/requirements-dev.txt` y luego `.venv\Scripts\python.exe -m unittest discover -s catalog/tests -t .` | `Ran 90 tests ... OK` |
| Colección, validador e índices | `python -m catalog.setup_db --comprobar` | Validador aplicado, 5 índices y los 4 documentos inválidos `rechazado` |
| Datos de prueba | `python -m catalog.seed --total 500` | 6 demo con id fijo y 494 de volumen |
| Volumen para medir | `python -m catalog.seed --total 50000` | 50 000 contenidos |
| Antes y después (RNF09, RNF10) | `python -m catalog.benchmark --repeticiones 15` | Escribe `docs/resultados_mongodb.md` |

Pantallas y API (las de administración exigen `admin_id` en la sesión, que guarda el login de administradores de Juli: 401 sin sesión, 403 sin rol, RNF02):

| Ruta | Para qué |
|---|---|
| `/catalogo/buscar/?perfil_id=&q=&type=&genre=&language=&year=&page=&pageSize=` | Búsqueda por prefijo de título con filtros y paginación (RF-BUS01 a 04). `?formato=json` devuelve `{items, page, pageSize, totalItems, totalPages}` |
| `/catalogo/contenido/<contentId>/?perfil_id=` | Detalle; en series, temporadas y episodios con botón Reproducir (RF-BUS05) |
| `/catalogo/series/<contentId>/?perfil_id=` | RF-BUS05 en JSON; 404 si no es una serie disponible |
| `/catalogo/admin/` | Lista con publicar y retirar (pide confirmación) (RF-CAT01 a 09) |
| `/catalogo/admin/nuevo/` y `/catalogo/admin/contenidos/<id>/editar/` | Registrar y editar con un formulario por campos que marca cada uno como obligatorio u opcional; series con temporadas y episodios; atributos adicionales (RF-CAT01 a 09) |
| `POST /catalogo/admin/contenidos/`, `.../<id>/`, `.../<id>/publicar/`, `.../<id>/retirar/`, `.../<id>/atributo/` | Las mismas acciones con cuerpo JSON. Errores 400 `{errors: [{field, reason}]}`, 404, 409 y 503 |

**Para Samuel (visualización):** `from catalog.services import catalogo_por_defecto` y luego `get_playable(content_id, episode_id=None)` (tipo, estado, clasificación, duración en segundos y datos del episodio, o `None`) y `get_summaries(ids)` (resúmenes con estado en una sola consulta). `catalog.seed` carga los mismos 4 contenidos de `scripts/semilla_mongo.py` con los mismos ids, títulos, estados y clasificaciones. "La ruta del café" ahora tiene dos temporadas y se agregan "Selva adentro" (serie 16+) y "Páramos que respiran" (documental). La búsqueda se integró con la reproducción y Mi lista desde la página de detalle, sin cambiar `viewing/`.

**Supuestos del catálogo:**

- No estaba la implementación de referencia (`~/ref_catalogo/catalogo_mongodb/`) en este equipo: se construyó a partir de `docs/modelo-de-datos.md` y de la especificación.
- El módulo vive en `catalog/` (la app que ya estaba asignada) y no en una carpeta nueva `catalogo/`.
- La búsqueda es por **prefijo** del título normalizado (`titleSearch`: minúscula, sin tildes) con una expresión regular anclada que usa el índice. Se cambió el índice de texto que proponía el modelo de datos porque ese índice solo encuentra palabras completas.
- `q` es opcional: sin `q` se navega el catálogo con los filtros. El género se compara exacto (como se guarda, por ejemplo `Drama`); el idioma se pasa a minúscula.
- Se exige al menos un país de producción y un idioma de audio. Los subtítulos, los entrevistados y las fuentes son opcionales.
- Solo se publica desde DRAFT, y una serie necesita al menos un episodio para publicarse. RETIRED es final: no se edita ni se vuelve a publicar.
- Los ids nuevos son UUID v4. Los ids demo fijos (`c1000000-...`, `e1000000-...`) solo tienen formato UUID, para conservar los de la semilla de Samuel.
- Los episodeId de episodios quitados se guardan en `retiredEpisodeIds` y no se aceptan de nuevo. Un índice único parcial impide que un episodeId esté en dos contenidos.
- Las ediciones usan una condición optimista sobre `updatedAt`: si otro administrador guardó antes, se responde 409.
- `setup_db` completa `titleSearch` en documentos cargados por otros scripts (solo agrega ese campo derivado).

Documentos: `docs/justificacion_mongodb.md` (RP17), `docs/modelo_documental.md` (RP15, índices) y `docs/bitacora_iag.md` (parte de Ivan de la reflexión sobre IA).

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

**17/11/2026 - Jose David: base relacional y contratación (en pruebas)**

- Scripts de PostgreSQL en `sql/postgres/` (ver tabla arriba). Conservan las tablas, tipos y nombres de restricciones del anexo. Las llaves usan `GENERATED BY DEFAULT AS IDENTITY`, que solo agrega el generador de valores.
- `ex_subs_no_overlap` impide en la base dos suscripciones superpuestas de la misma cuenta. El rango `[)` incluye el inicio y excluye el fin.
- Contratación en `/suscripcion/planes/` (RF-SUS01 a 10), con la lógica en `subscriptions/services.py`:
  - Bloquea la fila de la cuenta con `SELECT ... FOR UPDATE`.
  - Rechaza si existe una suscripción con `endsAt > ahora`, si los perfiles activos superan el máximo del plan o si el pago simulado se rechaza.
  - Inserta suscripción y pago en una sola transacción.
- Demostraciones para la sustentación:
  - `python manage.py demo_contratacion concurrencia --email carla@prueba.com`: dos contrataciones simultáneas, solo una queda registrada.
  - `python manage.py demo_contratacion fallo --email bruno@prueba.com`: fallo antes del commit, sin registros parciales.
- Se activó `django.contrib.messages` para mostrar el resultado de la contratación. No crea tablas.
- Pendiente: informe de ingresos por plan, comparación de índices y catálogo de objetos de la base relacional.

**17/11/2026 - Jose David: pruebas, informe de ingresos, índices, catálogo y Docker**

- Entorno completo en Docker: `docker-compose.yml` levanta PostgreSQL 18, MongoDB 8 y la aplicación (`Dockerfile`). Ver "Opción A".
- Scripts `01` a `05` ejecutados en PostgreSQL 18. Los 10 casos inválidos fallan con la restricción esperada.
- Contratación probada en pantalla y con `scripts/prueba_suscripciones.py`. Las dos demostraciones funcionan: la segunda solicitud espera el bloqueo y se rechaza, y el fallo no deja registros.
- Informe Ingresos por plan en `/suscripcion/informes/ingresos/` (RF-ADM03), con rango de fechas y exportación a CSV (RF-ADM05 para este informe). Los días se toman en hora de Colombia: un pago de las 7 p. m. del 17 se guarda como el 18 en UTC pero cuenta en el 17.
- Comparación de índices (RNF09): con `ix_payments_paidat` el informe de una semana (4 666 de 120 009 pagos) baja de 38 a 16 ms (mediana de cuatro corridas). Detalle y planes en `docs/comparacion-indices-postgres.md`.
- Catálogo de objetos de la base relacional (RP16, entrega previa) en `docs/catalogo-objetos-relacional.md`, comprobado contra la base con `06_catalogo.sql`.
- **Para Juli:** el informe exige `request.session['admin_id']`. El login de administradores debe guardar ahí el identificador del administrador de MongoDB; mientras tanto el informe responde 403 a todos. La prueba automática lo simula.
- **Para Samuel:** la exportación a CSV del informe de consumo puede seguir el mismo formato de `informe_ingresos_view` en `subscriptions/views.py`: UTF-8, separador coma, con encabezados y `text/csv`.

**18/11/2026 - Samuel: visualización, informe de consumo y fallos (PR #1 y #2)**

- Mi lista, autorización de reproducción contra las dos bases, reproducción simulada (START, PAUSE, SEEK, END), sesiones, progreso y Continuar viendo en `viewing/`.
- Conciliación de progreso (RNF07) y respuesta 503 cuando una de las bases no responde (RNF08).
- Informe de consumo en `/reportes/consumo/` (RF-ADM04) con CSV: por plan vigente al iniciar la sesión y tipo de contenido, con sesiones, perfiles distintos y minutos con dos decimales. Los días se toman en hora de Colombia.
- Cierre por inactividad (RNF08): `python manage.py cerrar_sesiones_inactivas` simula y con `--aplicar` cierra las sesiones `PLAYING` o `PAUSED` sin controles en `VIEWING_INACTIVITY_MINUTES` (30 por defecto), conservando la última posición. En Docker lo ejecuta `viewing-cleanup` cada 5 minutos. Escenarios POSTGRES_CAIDO, MONGO_CAIDO e INTERRUPCION en `docs/manejo-fallos-rnf08.md`.
- Datos de prueba: `docker compose exec -T web sh -c "python manage.py shell < scripts/semilla_mongo.py"`. Carga 4 contenidos y una sesión terminada por cada suscripción de ana (Básico y luego Estándar) y de diego (Básico y luego Premium). Así el informe de consumo de septiembre a noviembre muestra a un mismo perfil en planes distintos. Se puede repetir: reemplaza las mismas sesiones.
- Pruebas: `docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_<nombre>.py"` para `autorizacion`, `mi_lista`, `reproduccion`, `continuar_viendo`, `fallos_bd`, `reporte_consumo` y `sesiones_inactivas`. La de conciliación se corre aparte: `docker compose exec -T web sh -c "DJANGO_SETTINGS_MODULE=cineconecta.settings PYTHONPATH=/app python scripts/prueba_conciliacion.py"`. Todas pasan.

**24/11/2026 - Juli: login de administradores (RF-ADM01, RF-ADM02)**

- `/cuenta/admin/login/` busca el correo en la colección `admins` de MongoDB y compara la contraseña con bcrypt.
- Si es correcto guarda `admin_id` en la sesión. Los informes de ingresos y consumo y la administración del catálogo ya lo revisan en el servidor (RNF02): un cliente o alguien sin sesión recibe 403.
- Al iniciar sesión, como cliente o como administrador, se borra la sesión anterior para que no queden mezcladas.
- `scripts/semilla_admin.py` crea `admin@cineconecta.com` (contraseña `clave12345`) y el índice único sobre `email`.
- Pendiente: registro, perfiles, historial de suscripciones y pagos, control de acceso a otra cuenta y usuarios de base de datos con privilegios mínimos (RNF17).

**24/11/2026 - Juli: perfiles (RF-PER01 a 07, RNF15, RF-CUE06)**

- `/cuenta/perfiles/`: lista los perfiles activos de la cuenta y crea nuevos. Desde ahí se editan, desactivan y seleccionan. La lógica está en `accounts/perfiles.py`.
- Crear un perfil bloquea la fila de la cuenta con `SELECT ... FOR UPDATE`, revisa que haya suscripción vigente y cuenta los perfiles activos antes de insertar. Si llegan dos creaciones a la vez con un solo cupo, la segunda espera a que la primera termine, luego ve el plan lleno y se rechaza (RNF15). Es el mismo mecanismo de la contratación.
- El nombre repetido lo detecta el índice `ux_profiles_name_ci` de la base (sin importar mayúsculas).
- Desactivar solo cambia `isActive` a `'0'`; no se borra nada y su actividad en MongoDB queda igual.
- Seleccionar guarda `profile_id` en la sesión, que es lo que leen Mi lista y la reproducción.
- Todas las consultas filtran por el `accountId` de la sesión. Un perfil de otra cuenta responde 404, sin revelar si existe (RF-CUE06).
- `scripts/prueba_perfiles.py`: 11 pruebas, todas pasan.
- `prueba_reproduccion.py` fallaba porque contaba las sesiones `historica-*` de la semilla; corregido el 2026-11-26 (las excluye y limpia lo que deja una corrida interrumpida).
- Pendiente: registro, historial de suscripciones y pagos, y usuarios de base de datos con privilegios mínimos (RNF17).

**25/11/2026 - Juli: registro de cuentas (RF-CUE01 a 03)**

- `/cuenta/registro/` valida nombre (1 a 150), correo (formato y máximo 254) y contraseña (mínimo 8). Si algo está mal responde 400.
- El correo se guarda en minúscula. Si ya existe, el índice `ux_accounts_email_ci` rechaza el `INSERT` y se responde 409 "El correo ya está registrado".
- La contraseña se guarda solo como hash bcrypt de costo 12 con sal incluida. Las vistas de registro y login usan `sensitive_post_parameters`, así la contraseña no aparece en los reportes de error de Django.
- Al registrarse queda con la sesión iniciada.
- El login con credenciales inválidas ahora responde 401, como pide RF-CUE04.
- `scripts/prueba_registro.py`: 5 pruebas, todas pasan. Las de perfiles y las de Samuel siguen pasando.
- Pendiente: historial de suscripciones y pagos (RF-CUE05) y usuarios de base de datos con privilegios mínimos (RNF17).

**25/11/2026 - Juli: historial de suscripciones y pagos (RF-CUE05)**

- `/cuenta/historial/` lista las suscripciones de la cuenta con su plan, precio, inicio, fin, estado (VIGENTE o VENCIDA) y el pago (número, monto, fecha y referencia), de la más reciente a la más antigua. Usa el índice `ix_subs_account_start`.
- La cuenta sale de la sesión, no de la URL, así que nadie puede ver el historial de otra (RF-CUE06).
- Las fechas se guardan en UTC y se muestran en hora de Colombia.
- `scripts/prueba_historial.py`: 4 pruebas, todas pasan.
- Pendiente: usuarios de base de datos con privilegios mínimos (RNF17).

**25/11/2026 - Juli: usuarios de base de datos con privilegios mínimos (RNF17)**

- PostgreSQL: `sql/postgres/07_usuario_app.sql` crea `cineconecta_app` con permisos por tabla (ver "Probar los usuarios de base de datos"). Docker lo ejecuta en el primer arranque con `07_usuario_app.sh`; para una base ya creada: `docker compose exec postgres sh /sql/07_usuario_app.sh`. Django se conecta con `PG_APP_USER`.
- MongoDB: Docker ahora arranca con usuario `root` y autenticación. `scripts/mongo_usuarios.js` crea el rol `cineconecta_app` (leer, insertar, actualizar, borrar documentos y crear índices) y su usuario. La aplicación se conecta con él.
- `admins` tiene validador `$jsonSchema`: exige correo, rol `ADMIN`, fecha y que `passwordHash` sea un hash bcrypt.
- Comprobado: el usuario de la aplicación no puede borrar filas, cambiar planes o pagos, crear o borrar tablas ni colecciones, cambiar validadores ni crear usuarios. Todas las pruebas pasan con los usuarios nuevos, salvo `prueba_reproduccion.py`, que ya fallaba antes.
- `prueba_perfiles.py` y `prueba_registro.py` borran sus datos de prueba con el usuario dueño (`PG_USER`), porque el de la aplicación no puede borrar.
- **Para todos:** agregar al `.env` las variables nuevas de `.env.example` y empezar de cero una vez (`docker compose down -v` y `docker compose up -d --build`), porque MongoDB solo crea los usuarios con el volumen vacío. Después cargar `semilla_mongo.py` y `semilla_admin.py`.
- **Para Ivan:** `catalog.setup_db` usa `collMod`, que el usuario de la aplicación no tiene. Correrlo con el usuario `root` (ver el comando arriba).

**24/11/2026 - Ivan: catálogo en MongoDB**

- Colección `contents` con validador `$jsonSchema` (`oneOf` por tipo y atributos adicionales permitidos) y 5 índices (`catalog/setup_db.py`).
- Administración del catálogo (RF-CAT01 a 09): registrar en DRAFT, actualizar, publicar, retirar sin borrar, atributos nuevos sin migrar e ids no reutilizables. Validación en la aplicación con errores `[{field, reason}]`.
- Búsqueda (RF-BUS01 a 05): prefijo sin tildes, filtros combinables, paginación y detalle de serie. Exige un perfil activo de la cuenta y una suscripción vigente, y toma `maxAgeRating` de PostgreSQL.
- Carga (`catalog/seed.py`) y medición (`catalog/benchmark.py`). 90 pruebas pasan con mongomock. **Falta correrlo contra MongoDB**: la URI está pendiente y por eso no hay cifras.

**26/11/2026 - Jose David: interfaz**

- Todas las pantallas extienden `templates/base.html`, con menú según el tipo de sesión (cliente, administrador o visitante) y el perfil activo en la cabecera. Los mensajes de Django se muestran una sola vez desde la base.
- Estilo en `static/css/app.css` con tokens; fuentes autoalojadas en `static/fuentes/`. Referencia visual: taquilla y marquesina de un cine de barrio. Decisiones, paleta y contrastes en `docs/DESIGN.md`.
- La cartelera muestra afiches tipográficos con el color del tipo de contenido (no usa `coverUrl`, que son direcciones de ejemplo). Probado en escritorio y a 390 px.
- El inicio del administrador ahora enlaza la administración del catálogo. Al desactivar el perfil seleccionado también se borra `profile_name` de la sesión.
- `prueba_suscripciones.py` lee los mensajes y los planes con el marcado nuevo. Todas las pruebas pasan con la base recién cargada.

**27/11/2026 - Jose David: ajustes de interfaz pedidos en la revisión**

- Todo en español: tipos, estados, idiomas y nombres de campo en los errores se traducen al mostrarlos (`catalog/etiquetas.py`, filtros `es`, `idioma` e `idiomas` en `catalog/templatetags/espanol.py`). En la base siguen los códigos en inglés del modelo.
- Ubicación y carga: migas de pan en las pantallas de administración, menú marcado también en registrar y editar, y en todo formulario el botón pasa a "Procesando…" o "Buscando…" con un indicador y no admite doble envío (script en `base.html`). Retirar pide confirmación.
- La búsqueda usa menús desplegables de género, idioma de audio y año con los valores que existen en lo publicado para la clasificación del perfil (`Catalogo.opciones_filtro`).
- Los avisos de registrar, editar, publicar y retirar muestran solo el título (por ejemplo, «El páramo infinito» se publicó.). La lista ya no muestra el identificador.
- Registrar y editar contenido ya no piden JSON: formulario por campos, con obligatorio u opcional en cada uno, que conserva lo escrito si hay errores. La API JSON no cambió.
- Mi lista respeta la clasificación del perfil: el selector solo ofrece lo publicado y permitido, y el servidor rechaza agregar algo por encima de la clasificación (403, `CLASIFICACION_NO_PERMITIDA`). Lo guardado antes de esta regla se muestra como "No permitido para este perfil" y sin botón de reproducir.
- Los errores de las pantallas (reproducir no permitido, duplicados, perfil ajeno, acceso de un cliente a administración) se muestran en una página con el mismo código HTTP y un botón para volver (`templates/error.html`), en vez de JSON o texto plano. Las respuestas JSON de la API no cambian.
- Pruebas por HTTP: `scripts/prueba_formulario_catalogo.py` y `scripts/prueba_pantallas.py` (recorrido de visitante, cliente y administrador). Se corren con `docker compose exec -T web sh -c "python manage.py shell < scripts/<nombre>.py"`. Todas las pruebas pasan con la base recién cargada.

**28/11/2026 - Jose David: revisión contra la rúbrica e integración del trabajo de Juli**

- Se fusionó la rama `feat/cuentas-perfiles` de Juli (historial RF-CUE05, usuarios de privilegios mínimos RNF17 y validador de `admins`), que había quedado fuera de `main` porque se subió después de fusionar el PR #5. Conflictos resueltos en `README.md` y `templates/home.html`; `historial.html` ahora extiende `base.html` y se enlaza desde el inicio y desde Planes.
- `semillas` entra a MongoDB como `root`, porque `collMod` y `dropIndex` no están en el rol de la aplicación. `web` y `viewing-cleanup` siguen con `cineconecta_app`. **Para todos:** agregar al `.env` las variables nuevas de `.env.example` y empezar de cero una vez (`docker compose down -v` y `docker compose up -d --build`).
- Seguridad: el control de reproducción solo acepta `simulated_seconds` con `DJANGO_DEBUG=1` (las pruebas lo usan; sin esto un cliente podía inflar el tiempo visto). Los dos logins ejecutan bcrypt aunque el correo no exista, así el tiempo de respuesta no revela qué correos están registrados.
- Documentos nuevos: `docs/entrega-previa.md` (la entrega del 25/11), `docs/requerimientos-implementados.md` (estado y evidencia de cada RF y RNF) y `docs/presentacion/guion-sustentacion.md` (orden de la demostración y consultas para mostrar en las bases). Sección "Entregables" al inicio de este README. Se corrigieron textos desactualizados en `docs/modelo-de-datos.md` (consulta con `$text`, índices "propuestos").
- Probado con `docker compose down -v`: las 14 pruebas de `scripts/`, la de conciliación y las 91 de `catalog/tests` pasan; las dos demostraciones de contratación y las rutas de rechazo de la sustentación funcionan con los usuarios de privilegios mínimos.
