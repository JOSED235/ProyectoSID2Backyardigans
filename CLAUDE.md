# Contexto del proyecto CineConecta

Este archivo resume el estado del proyecto para no tener que analizar todo el repositorio en cada sesión.
**Regla:** al terminar cualquier trabajo, actualizar la sección "Estado actual" y "Siguientes pasos" de este archivo (y la sección "Avances" del README si es un avance del equipo).

## Ubicación

Copia de trabajo de Jose David: `C:\JoseDev\TrabajosUniversidad\ProyectoSID2Backyardigans` (antes `D:\devJose\...`, que no existe en este equipo). No trabajar en la carpeta de Google Drive (`G:\Mi unidad\01_Universidad\06_Sexto Semestre\SID2\...`): hace muy lento el venv y `unzip` se cuelga. Sincronizar mediante git, no copiando archivos.

Entorno: `docker compose up -d --build` levanta `postgres` (18), `mongo` (8), `web` (Django, `Dockerfile`, código montado con recarga) y `viewing-cleanup` (cada 300 s ejecuta `cerrar_sesiones_inactivas --aplicar`, RNF08). `web` y `viewing-cleanup` reciben `PG_HOST=postgres`, `PG_PORT=5432` y `MONGO_URI=mongodb://mongo:27017` desde `docker-compose.yml`; el `.env` queda para el equipo. El `.env` local de Jose David usa `PG_PORT=5433` (hay un PostgreSQL 16 local) y `WEB_PORT=8001` (otro programa ocupa el 8000). El primer arranque ejecuta `01` y `02`; los demás scripts con `MSYS_NO_PATHCONV=1 docker compose exec -T postgres psql -U postgres -d cineconecta -f /sql/<script>.sql`. Empezar de cero: `docker compose down -v`.

## Qué es

Proyecto de la materia SID2 (6.º semestre). Plataforma de streaming simulada con persistencia políglota:

- **PostgreSQL**: `accounts`, `profiles`, `plans`, `subscriptions`, `payments` (modelo del anexo del enunciado, sin cambios estructurales).
- **MongoDB**: `contents` (MOVIE/SERIES/DOCUMENTARY con temporadas y episodios embebidos), `my_list`, `viewing_sessions`, `viewing_progress`, `admins`.

Stack: Python 3.12, Django 5.2, psycopg 3, PyMongo, bcrypt, python-dotenv.

## Documentos de referencia

- `docs/EnunciadoPlataformaCineConecta.docx`: enunciado.
- `docs/Especificación de requerimientos SID2.docx`: RF-CUE01..06, RF-PER01..07, RF-SUS01..10, RF-CAT01..09, RF-BUS01..05, RF-VIS01..11, RF-ADM01..05, RNF01..17.
- `docs/modelo-de-datos.md`: MER Barker, objetos SQL agregados (exclusión de solapes con `btree_gist`, CHECKs, índices), esquemas e índices de MongoDB, integración entre bases. Fuente de verdad del modelo.
- `docs/proyecto-Eval3(Rubrica).csv` (codificación Windows-1252): rúbrica. Pesos: sustentación 30 %, MongoDB 15 %, justificación políglota 10 %, modelo documental 10 %, integración 10 %, transacciones/concurrencia 10 %, BD relacional y datos de prueba 5 %, índices con planes antes/después 5 %, seguridad 5 %.
- Leer los `.docx` con PowerShell (`System.IO.Compression.ZipFile` sobre `word/document.xml`). `unzip` en Git Bash se cuelga en Google Drive.

## Convenciones del código

- No se usan el ORM de usuarios, el admin ni las migraciones de Django. SQL directo con `django.db.connection.cursor()`.
- MongoDB vía `from cineconecta.mongo import db`.
- Sesión en cookie firmada (`signed_cookies`), guarda `account_id` y `account_name`.
- Columnas en camelCase sin comillas en SQL (`accountId`); PostgreSQL las guarda en minúscula. El script de tablas no debe usar comillas.
- Credenciales en `.env` (ver `.env.example`), nunca en el código.
- Código y textos en español; nombres de tablas y columnas en inglés como el anexo.
- Commits sin coautoría de Claude.

## Tareas por persona (estado al 2026-11-18)

División por módulos verticales: cada persona tiene backend, pantallas, datos de prueba y un tema de la rúbrica que defender en la sustentación individual. `[x]` hecho, `[~]` en curso o parcial, `[ ]` pendiente.

**Jose David: base relacional, suscripciones y pagos** (`sql/postgres/`, `subscriptions/`)
- [x] Scripts en `sql/postgres/`: `01_esquema.sql`, `02_datos.sql` (5 cuentas, contraseña `clave12345`), `03_volumen.sql` (20 000 cuentas, 120 000 suscripciones y pagos), `04_casos_invalidos.sql` (10 rechazos, todos con la restricción esperada). Ejecutados el 2026-11-17 en Docker.
- [x] Contratación en `subscriptions/services.py` (`contratar`) y pantalla `/suscripcion/planes/`. Probada por HTTP: rechazos por perfiles de sobra, pago rechazado y suscripción vigente; contratación aceptada.
- [x] `python manage.py demo_contratacion concurrencia|fallo --email ...` (RNF04, RNF05). Probado: B espera el bloqueo y se rechaza; el fallo no deja registros. Para repetir: `docker compose down -v && docker compose up -d`.
- [x] Informe de ingresos por plan (RF-ADM03) y CSV (RF-ADM05 para ingresos): `informe_ingresos` en services, `/suscripcion/informes/ingresos/?desde=&hasta=&formato=csv`. Los días se interpretan en `America/Bogota` y se convierten a UTC (`_inicio_del_dia_utc`). Exige `request.session['admin_id']`, que debe guardar el login de administradores de Juli (nota en el README).
- [x] Comparación antes y después (RNF09, RP19): `05_indices_antes_despues.sql`, `ix_payments_paidat`, 38 a 16 ms (mediana), `Seq Scan` a `Bitmap Index Scan`. Documento: `docs/comparacion-indices-postgres.md`.
- [x] Entrega previa: catálogo de objetos (RP16) en `docs/catalogo-objetos-relacional.md`, comprobado con `06_catalogo.sql`. Sin vistas ni procedimientos (justificado en el documento).
- [x] Prueba automática por HTTP: `scripts/prueba_suscripciones.py` (necesita base recién cargada). Ver la tabla "Probar suscripciones" del README.
- Pendiente de Jose David: solo la reflexión sobre IA (parte propia) y el ensayo de la sustentación, que son de todos.

**Juli: cuentas, perfiles y seguridad** (`accounts/`)
- [~] Esqueleto, conexión a las dos bases y `.env` hechos (RNF16). Faltan los usuarios de BD con privilegios mínimos (RNF17).
- [~] Login, logout, verificación con bcrypt y sesión hechos (RF-CUE04). Faltan registro (CUE01-03), historial de suscripciones y pagos (CUE05) y el control de acceso a datos de otra cuenta (CUE06).
- [ ] Perfiles: crear, editar, desactivar, seleccionar, con límite del plan y control de creaciones simultáneas (RF-PER01 a 07, RNF15).
- [ ] Login de administradores en MongoDB y verificación de permisos en el servidor (RF-ADM01, RF-ADM02, RNF01 a 03).
- [~] README con instrucciones de ejecución (existe, se va actualizando).

**Ivan: catálogo en MongoDB** (`catalog/`, rama `feat/catalogo-mongodb`)
- [x] `contents` con `$jsonSchema` (`oneOf` por tipo, admite atributos adicionales) y 5 índices: `python -m catalog.setup_db [--comprobar]`.
- [x] Administración RF-CAT01 a 09 en `catalog/services.py` (`Catalogo`) y `/catalogo/admin/` (exige `admin_id`). Se crea en DRAFT, los ids los genera el servidor, retirar no borra, `retiredEpisodeIds` y condición optimista sobre `updatedAt`.
- [x] Búsqueda RF-BUS01 a 05 en `/catalogo/buscar/` y `/catalogo/contenido/<id>/`: prefijo sobre `titleSearch` (sin tildes), filtros, paginación y detalle de serie. Perfil y suscripción con las funciones de `viewing/services.py`. Para Samuel: `get_playable` y `get_summaries`.
- [x] `python -m catalog.seed --total N`: 6 demo con id fijo (los 4 de `semilla_mongo.py` más 2) y volumen determinista. `python -m catalog.benchmark` escribe `docs/resultados_mongodb.md`.
- [x] Documentos: `docs/justificacion_mongodb.md` (RP17), `docs/modelo_documental.md` (RP15, índices) y `docs/bitacora_iag.md`.
- [x] 90 pruebas con mongomock: `.venv\Scripts\python.exe -m unittest discover -s catalog/tests -t .` (requiere `pip install -r catalog/requirements-dev.txt`).
- [ ] **Pendiente:** correr `setup_db --comprobar`, `seed --total 500`, `seed --total 50000` y `benchmark` contra MongoDB. La URI de Atlas no se ha entregado; sirve el `mongo` de Docker. Sin esto no hay `docs/resultados_mongodb.md`.

**Samuel: actividad de visualización e integración** (`viewing/`, `reports/`)
- [x] PR #1 fusionado el 2026-11-17 (rama `feat/visualizacion-integracion`): Mi lista, autorización de reproducción en las dos bases, reproducción simulada (START/PAUSE/SEEK/END), sesiones, progreso, Continuar viendo, conciliación de progreso (RNF07, `conciliar_progreso_perfil`), respuestas 503 ante caída de una base (RNF08) e informe de consumo con CSV en `/reportes/consumo/`.
- Datos de prueba: `docker compose exec -T web sh -c "python manage.py shell < scripts/semilla_mongo.py"` (4 contenidos). Pruebas: `scripts/prueba_*.py` con el mismo comando; `prueba_conciliacion.py` se corre con `DJANGO_SETTINGS_MODULE=cineconecta.settings PYTHONPATH=/app python scripts/prueba_conciliacion.py` (bajo `manage.py shell` no ejecuta nada). Las 8 pasaron el 2026-11-18.
- [x] PR #2 fusionado el 2026-11-18: RF-ADM04 con `perfilesDistintos` (`$addToSet`) y minutos `Decimal` a dos decimales (`formatear_minutos`); RNF08 con `cerrar_sesiones_inactivas` en `viewing/services.py` (simula por defecto, `--aplicar` cierra; condición optimista sobre `state` y `lastEventAt`; no toca `viewing_progress`), `VIEWING_INACTIVITY_MINUTES` (30) y `docs/manejo-fallos-rnf08.md`. Pruebas `prueba_reporte_consumo.py` (incluye un perfil con dos planes históricos) y `prueba_sesiones_inactivas.py`.
- [x] Datos de prueba históricos: `semilla_mongo.py` (`cargar_sesiones_historicas`) crea 5 sesiones `ENDED` con `_id` `historica-<subscriptionId>`, una por suscripción ya iniciada de ana (Básico, Estándar) y diego (Básico, Premium). Las fechas se leen de PostgreSQL. No toca `viewing_progress`. Parte de Samuel terminada.

**Entre todos**
- [x] Elegir lenguaje y framework: Python con Django.
- [ ] Reflexión sobre el uso de IA: cada uno escribe su parte, Juli la compila.
- [ ] Ensayo del flujo completo de la sustentación.

**Orden**
1. Juli monta el esqueleto (hecho); Jose David e Ivan crean las dos bases con datos.
2. Cuentas y perfiles, catálogo y contratación avanzan en paralelo.
3. Samuel empieza con Mi lista y la lógica de sesiones sobre los datos cargados. La autorización de reproducción se cierra cuando existan perfiles y suscripciones.

## Notas técnicas

- Tipos del anexo (imagen en el enunciado): `INTEGER`, `VARCHAR2(n)`, `NUMBER(12,2)`, `TIMESTAMP`, `CHAR(1)`. Nombres de restricciones del anexo: `pk_*`, `fk_subs_account`, `fk_subs_plan`, `fk_profiles_account`, `fk_payments_subscription`, `uq_payments_subscription`, `uq_payments_reference`, `uq_plans_name`, `ux_accounts_email_ci`, `ux_profiles_name_ci`.
- `USE_TZ = True`: Django pone la sesión de PostgreSQL en UTC. Las fechas se guardan en UTC en columnas `TIMESTAMP` (sin zona).
- Python: usar `.venv\Scripts\python.exe` (venv creado con `requirements.txt`). Fuera del venv usar `py -3.12`; el alias `python` no existe. En este equipo hay un PostgreSQL 16 local (servicio `postgresql-16`, detenido, requiere admin); se usa el de Docker. La consola de Git Bash muestra mal las tildes de `manage.py` (usar `PYTHONIOENCODING=utf-8`).

## Bitácora de sesiones

- 2026-11-17: repaso general del proyecto; se crea este archivo. Se agregan las tareas por persona. Jose David: scripts de PostgreSQL, servicio y pantalla de contratación, comando de demostración. Se activa `django.contrib.messages` en settings (sin tablas, guarda en la sesión). README actualizado (scripts SQL, cuentas de prueba, avance). Repo copiado a `D:\devJose\ProyectoSID2Backyardigans`. Falta `.env` local con la contraseña de PostgreSQL para probar.
- 2026-11-17 (2): repo ahora en `C:\JoseDev\...`. Entorno completo en Docker (`Dockerfile`, `docker-compose.yml`, `.dockerignore`, `WEB_PORT`). Scripts 01 a 06 ejecutados; contratación, demos e informe probados dentro de Docker. Corregido: el informe tomaba los días en UTC (ahora hora de Colombia) y los planes sin pagos salían como `0` en vez de `0.00`. Catálogo de objetos y documento de índices escritos. Se quita del README la sección temporal "Probar el login sin el script de las tablas". Parte de Jose David terminada.
- 2026-11-17 (3): revisado y fusionado el PR #1 de Samuel (visualización, reportes, conciliación). Todas sus pruebas pasan en Docker.
- 2026-11-17 (4): el informe de consumo ahora toma los días en hora de Colombia (reutiliza `_inicio_del_dia_utc`); quitadas líneas en blanco al inicio de `settings.py` y dos `urls.py`. Revisados RF-ADM04 y RNF08 contra la especificación: quedan tres pendientes de Samuel.
- 2026-11-18: revisado y fusionado el PR #2 de Samuel (RF-ADM04 perfiles distintos, RNF08 cierre por inactividad). Conflicto en `reports/services.py` con el cambio de hora de Colombia: se conservan ambos. El documento de RNF08 describía el servicio `viewing-cleanup` pero no estaba en `docker-compose.yml`; se agregó. README con la sección de avances de Samuel. Las 8 pruebas de visualización y reportes pasan en Docker (`prueba_suscripciones` no se corrió: necesita base recién cargada).
- 2026-11-18 (2): sesiones históricas con cambio de plan en `semilla_mongo.py` (último pendiente de Samuel). Informe de consumo 2026-09-01 a 2026-11-30: Básico, Estándar y Premium con un perfil distinto cada uno. Quedan Ivan (catálogo completo) y Juli (registro, perfiles, login de administradores, RNF17).
- 2026-11-24: catálogo de Ivan en `catalog/` (esquema, validación, administración, búsqueda, semilla, benchmark y documentos) en un solo commit sobre `feat/catalogo-mongodb`; 90 pruebas con mongomock. No se ha probado contra MongoDB (URI pendiente y Docker apagado). Rutas nuevas: `/catalogo/` en `cineconecta/urls.py` y un enlace en `home.html`.
