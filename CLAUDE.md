# Contexto del proyecto CineConecta

Este archivo resume el estado del proyecto para no tener que analizar todo el repositorio en cada sesión.
**Regla:** al terminar cualquier trabajo, actualizar la sección "Estado actual" y "Siguientes pasos" de este archivo (y la sección "Avances" del README si es un avance del equipo).

## Ubicación

Copia de trabajo de Jose David: `D:\devJose\ProyectoSID2Backyardigans` (copiada el 2026-11-17 desde `G:\Mi unidad\01_Universidad\06_Sexto Semestre\SID2\ProyectoSID2Backyardigans`). Se trabaja en `D:`: Google Drive hace muy lento el venv y algunos comandos (`unzip` se cuelga). La carpeta de Drive queda como estaba al copiar; sincronizar mediante git, no copiando archivos.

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

## Tareas por persona (estado al 2026-11-17)

División por módulos verticales: cada persona tiene backend, pantallas, datos de prueba y un tema de la rúbrica que defender en la sustentación individual. `[x]` hecho, `[~]` en curso o parcial, `[ ]` pendiente.

**Jose David: base relacional, suscripciones y pagos** (`sql/postgres/`, `subscriptions/`)
- [~] Scripts en `sql/postgres/`: `01_esquema.sql` (tablas del anexo + CHECKs, exclusión de solapes, índices), `02_datos.sql` (5 cuentas de prueba, contraseña `clave12345`), `03_volumen.sql` (20 000 cuentas, 120 000 suscripciones y pagos), `04_casos_invalidos.sql` (10 rechazos esperados, revierte todo). Escritos, **sin ejecutar todavía** contra una base real.
- [~] Contratación en `subscriptions/services.py` (`contratar`: `FOR UPDATE` sobre la cuenta, rechazo si hay suscripción con `endsAt > ahora`, si sobran perfiles o si el pago se rechaza; inserta suscripción y pago en un `transaction.atomic`). Pantalla `/suscripcion/planes/`. **Sin probar.**
- [~] `python manage.py demo_contratacion concurrencia|fallo --email ...` (RNF04, RNF05). **Sin probar.**
- [ ] Informe de ingresos por plan (RF-ADM03).
- [ ] Comparación antes y después de una consulta en PostgreSQL (RNF09).
- [ ] Entrega previa: catálogo de objetos de la base relacional.

**Juli: cuentas, perfiles y seguridad** (`accounts/`)
- [~] Esqueleto, conexión a las dos bases y `.env` hechos (RNF16). Faltan los usuarios de BD con privilegios mínimos (RNF17).
- [~] Login, logout, verificación con bcrypt y sesión hechos (RF-CUE04). Faltan registro (CUE01-03), historial de suscripciones y pagos (CUE05) y el control de acceso a datos de otra cuenta (CUE06).
- [ ] Perfiles: crear, editar, desactivar, seleccionar, con límite del plan y control de creaciones simultáneas (RF-PER01 a 07, RNF15).
- [ ] Login de administradores en MongoDB y verificación de permisos en el servidor (RF-ADM01, RF-ADM02, RNF01 a 03).
- [~] README con instrucciones de ejecución (existe, se va actualizando).

**Ivan: catálogo en MongoDB** (`catalog/`)
- [ ] Colección `contents` con validador `$jsonSchema` e índices, y carga del catálogo (los tres tipos, series con varias temporadas, volumen grande para mediciones). El diseño ya está en `docs/modelo-de-datos.md`.
- [ ] Administración del catálogo: registrar, actualizar, publicar, retirar (RF-CAT01 a 09).
- [ ] Búsqueda por título, filtros, paginación y detalle de serie (RF-BUS01 a 05, RNF10, RNF11).
- [ ] Comparación antes y después de una consulta en MongoDB (RNF09).
- [ ] Entrega previa: justificación de la adecuación de MongoDB, con ventajas y limitaciones.

**Samuel: actividad de visualización e integración** (`viewing/`)
- [ ] Mi lista (RF-VIS01, RF-VIS02).
- [ ] Autorización de reproducción consultando las dos bases, y pruebas de rechazo por suscripción vencida y clasificación no permitida (RF-VIS03, RF-VIS04, RNF06).
- [ ] Reproducción simulada, sesiones, progreso y Continuar viendo (RF-VIS05 a 11).
- [ ] Informe de consumo por plan y tipo de contenido, y exportación a CSV de los dos informes (RF-ADM04, RF-ADM05).
- [ ] Comportamiento ante caída de una base, y carga de sesiones históricas bajo distintos planes (RNF07, RNF08).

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
- Python: usar `.venv\Scripts\python.exe` (venv creado en `D:` con `requirements.txt`). Fuera del venv usar `py -3.12`; el alias `python` no existe. PostgreSQL 18 está instalado en `C:\Program Files\PostgreSQL\18\bin`.

## Bitácora de sesiones

- 2026-11-17: repaso general del proyecto; se crea este archivo. Se agregan las tareas por persona. Jose David: scripts de PostgreSQL, servicio y pantalla de contratación, comando de demostración. Se activa `django.contrib.messages` en settings (sin tablas, guarda en la sesión). README actualizado (scripts SQL, cuentas de prueba, avance). Repo copiado a `D:\devJose\ProyectoSID2Backyardigans`. Falta `.env` local con la contraseña de PostgreSQL para probar.
