# Guion de exposición por integrante

Qué presenta cada uno, en qué orden y qué decir. La repartición sigue lo que cada uno hizo según el historial de git y los PR fusionados. Los pasos técnicos de la demo (cuentas, orden, consultas) están en [guion-sustentacion.md](guion-sustentacion.md); las diapositivas en [diapositivas.html](diapositivas.html).

Duración total: unos 30 minutos. La sustentación individual (30 % de la nota) evalúa a cada uno sobre su módulo y con escenarios nuevos, así que cada uno debe dominar su parte y poder explicar el flujo completo.

## Quién hizo qué

| Integrante | Módulo | Commits y PR | Defiende en la rúbrica |
|---|---|---|---|
| **Jose David Rodriguez** | Base relacional, suscripciones y pagos, Docker, interfaz | Especificación y MER Barker; scripts `sql/postgres/01` a `06`; `subscriptions/` (contratación, demos, informe de ingresos); comparación de índices; catálogo de objetos; Docker con `semillas` y `viewing-cleanup`; sesiones históricas de la semilla; interfaz (`base.html`, `app.css`); revisión y fusión de los PR; revisión final contra la rúbrica | BD relacional y datos (5 %), transacciones y concurrencia (10 %), índices de PostgreSQL (parte del 5 %), justificación del lado relacional |
| **Maria Juliana Marin** | Cuentas, perfiles y seguridad | Esqueleto Django y README inicial; login y logout con bcrypt y cookie firmada; login de administradores en MongoDB; registro; perfiles con `FOR UPDATE` (PR #5); historial de suscripciones y pagos; usuarios de privilegios mínimos en las dos bases; validador de `admins` | Seguridad y control de acceso (5 %), perfiles concurrentes (RNF15) |
| **Ivan Quintero** | Catálogo en MongoDB | `catalog/`: esquema `$jsonSchema` con `oneOf`, índices, `validation.py`, administración, búsqueda, semilla determinista, benchmark, 91 pruebas, `justificacion_mongodb.md` y `modelo_documental.md` (PR #3 y #4) | Implementación MongoDB (15 %), modelo documental (10 %), justificación políglota del lado documental (10 %), índices de MongoDB |
| **Samuel Granda** | Actividad de visualización e integración | `viewing/` y `reports/`: Mi lista, autorización con las dos bases, reproducción, Continuar viendo, conciliación (PR #1); informe de consumo con perfiles distintos y cierre por inactividad (PR #2); validadores de `my_list` y `viewing_*` (PR #6) | Integración entre bases (10 %), colecciones de actividad del modelo documental |

## Orden de la exposición

| # | Diapositiva | Presenta | Min |
|---|---|---|---|
| 1-3 | Portada, agenda, el problema | Jose David | 2 |
| 4 | Qué va en cada base | Jose David (filas de PostgreSQL) e Ivan (filas de MongoDB) | 1,5 |
| 5 | Ventajas y límites de MongoDB | Ivan | 1,5 |
| 6 | Base relacional | Jose David | 1,5 |
| 7 | Modelo documental | Ivan (`contents`) y Samuel (actividad) | 1,5 |
| 8 | Integración entre bases | Samuel | 1,5 |
| 9 | Transacciones y concurrencia | Jose David (contratación) y Juli (perfiles) | 1,5 |
| 10 | Índices antes y después | Jose David (PostgreSQL) e Ivan (MongoDB) | 1,5 |
| 11 | Seguridad | Juli | 1,5 |
| 12-13 | Requerimientos y datos de prueba | Jose David | 1,5 |
| 14-18 | Demo en vivo | Cada uno su paso (ver abajo) | 12 |
| 19 | Repartición | Juli | 0,5 |
| 20-23 | Una diapositiva por integrante | Cada uno la suya | 2 |
| 24 | Reflexión sobre IA | Una frase cada uno; Juli abre | 1 |
| 25 | Preguntas | Juli | |

Navegación: flechas o clic para avanzar, `N` muestra las notas del orador (traen respuestas a preguntas probables), `F` pantalla completa.

---

## Jose David Rodriguez

**Diapositivas:** 1 a 4, 6, 9, 10 (PostgreSQL), 12, 13, 14, 20. **Demo:** contratación (paso 1), informe de ingresos, concurrencia y fallo. **Preparación previa:** levantar Docker desde cero y abrir los dos clientes de base de datos (pasos de [guion-sustentacion.md](guion-sustentacion.md), "Antes de entrar").

### Apertura (diapositivas 1 a 4)

- "CineConecta es una plataforma de streaming simulada con persistencia políglota: PostgreSQL para el negocio y MongoDB para el catálogo y la actividad."
- Agenda: decir quién presenta cada bloque y que las dos bases quedan abiertas toda la presentación.
- El problema: "La regla de oro de la integración es que ninguna operación escribe en las dos bases a la vez. Contratar y perfiles escriben solo en PostgreSQL; catálogo, Mi lista y reproducción escriben solo en MongoDB, después de leer PostgreSQL. Así no dependemos de transacciones distribuidas."
- Qué va en cada base (lado relacional): cuentas, perfiles, planes, suscripciones y pagos tienen relaciones fijas, unicidad de correo y nombre de perfil, periodos que no se pueden superponer y pago con suscripción atómicos. Eso es exactamente lo que da una base relacional con restricciones y transacciones ACID. Ceder la palabra a Ivan para las filas de MongoDB.

### Base relacional (diapositiva 6)

- "Conservamos el anexo intacto: las 5 tablas, columnas, tipos y nombres de restricciones (RNF12). Solo se adaptaron tipos de Oracle a PostgreSQL: `VARCHAR2` a `VARCHAR`, `NUMBER(12,2)` a `NUMERIC(12,2)`."
- "Agregamos lo que el negocio exige y el anexo no tenía (RNF13): la restricción `ex_subs_no_overlap` con `btree_gist` sobre `tsrange(startsAt, endsAt, '[)')`, siete `CHECK` y cuatro índices."
- "No usamos vistas ni procedimientos: las reglas que no caben en una restricción están en una transacción de la aplicación, donde se pueden mostrar y probar."
- Mostrar en el cliente de PostgreSQL: correr `04_casos_invalidos.sql` si hay tiempo (10 inserciones inválidas, cada una rechazada por su restricción).
- Archivos: `sql/postgres/01_esquema.sql`, `docs/catalogo-objetos-relacional.md`, `docs/modelo-de-datos.md`.

### Transacciones y concurrencia (diapositiva 9)

- "Para que una cuenta nunca tenga dos suscripciones vigentes hay tres defensas."
  1. "Una transacción: bloqueo de la cuenta, comprobaciones, insert de la suscripción e insert del pago dentro del mismo `transaction.atomic`. Si algo falla, rollback y no queda ninguno (RF-SUS05, RNF04)."
  2. "`SELECT ... FOR UPDATE` sobre la fila de la cuenta: la segunda solicitud espera, después ve la suscripción nueva y se rechaza (RNF05)."
  3. "La restricción `EXCLUDE` en la base, como última defensa aunque algo se saltara el bloqueo."
- Ceder a Juli: "El mismo bloqueo protege el máximo de perfiles; Juli lo explica."
- Código: `subscriptions/services.py` (`contratar`) y `subscriptions/management/commands/demo_contratacion.py`.

### Índices, lado PostgreSQL (diapositiva 10)

- "El informe de ingresos filtra pagos por fecha. Con 120 009 pagos y una semana de rango, sin índice hace `Seq Scan`; con `ix_payments_paidat` hace `Bitmap Index Scan`, de 38 a 16 ms en la mediana de 4 corridas."
- "Es `Bitmap` y no `Index Scan` porque una semana trae miles de filas dispersas y conviene leer las páginas en orden."
- Documento: `docs/comparacion-indices-postgres.md`. Ceder a Ivan para MongoDB.

### Requerimientos y datos de prueba (diapositivas 12 y 13)

- Abrir `docs/requerimientos-implementados.md`: los 53 RF y 17 RNF con dónde están y qué prueba los respalda. "Todo se probó el 28 de noviembre desde cero."
- Datos: cinco cuentas con historia, cada una para un caso (vigente, vencida, sin plan, plan lleno, perfiles de sobra), 10 casos inválidos, 20 000 cuentas y 120 009 pagos de volumen (`03_volumen.sql`). "Las sesiones históricas bajo planes distintos de ana y diego son las que permiten probar el informe de consumo con cambio de plan."

### Demo

- **Paso 1, contratación (carla):** entrar con `carla@prueba.com`, Planes, Estándar, "Aprobar el pago". Mostrar en SQL la consulta A: una suscripción con su pago.
- **Informe de ingresos (ventana privada, administrador):** desde `2026-08-01` hasta mañana. "Los días se interpretan en hora de Colombia y se convierten a UTC, que es como se guardan. El informe agrega los pagos antes de unir con planes, para que use el índice." Exportar a CSV. Desde la ventana del cliente abrir la misma dirección: 403.
- **Concurrencia:** después de que se registre la cuenta nueva, correr `demo_contratacion concurrencia --email prueba.concurrencia@prueba.com`. Narrar: "A crea la suscripción y espera 3 segundos antes del commit; B espera el bloqueo y al entrar ve la suscripción de A y se rechaza." Consulta A: 1 vigente, 1 pago.
- **Fallo:** `demo_contratacion fallo --email bruno@prueba.com`. "Inserta suscripción y pago, falla antes del commit y no queda nada." Consultas B y C: 0. "El hueco en la secuencia de `subscriptionId` no es un registro parcial: las secuencias no son transaccionales."

### Su diapositiva (20) y preguntas

| Pregunta | Respuesta |
|---|---|
| ¿Qué pasa si se quita el `FOR UPDATE`? | Dos solicitudes ven "sin suscripción" a la vez; la segunda choca con el `EXCLUDE` y da un error de la base en vez de un mensaje claro. Y el máximo de perfiles sí se rompería, porque no hay restricción que cuente filas. |
| ¿Por qué `endsAt > ahora` y no solo la vigente? | Cubre la vigente y cualquiera futura: una transacción que esperó el bloqueo no crea un periodo superpuesto. |
| ¿Por qué el rango `[)`? | Incluye el inicio y excluye el fin: una suscripción puede empezar justo cuando termina la anterior. |
| ¿Por qué `btree_gist`? | El índice GiST de la exclusión combina `=` sobre un entero con `&&` sobre rangos; `btree_gist` da el `=` en GiST. |
| ¿Y si el pago real tardara 30 s? | Retendría el bloqueo de la cuenta. Se cobraría fuera de la transacción y se registraría después, con la referencia única del pago como idempotencia. |

---

## Maria Juliana Marin

**Diapositivas:** 9 (perfiles), 11, 19, 21, 24 (abre), 25. **Demo:** perfil de carla (paso 2), historial, rechazo por máximo de perfiles, registro de la cuenta para la concurrencia, privilegios mínimos.

### Perfiles concurrentes (diapositiva 9, después de Jose David)

- "Crear un perfil también bloquea la fila de la cuenta con `FOR UPDATE`, cuenta los perfiles activos y compara con el máximo del plan vigente. Si dos solicitudes crean un perfil con un solo cupo libre, la segunda espera, ve el perfil nuevo y se rechaza con 409 (RNF15)."
- "Aquí no basta una restricción de la base: ninguna restricción cuenta filas. Por eso el bloqueo es la defensa."
- Código: `accounts/perfiles.py`.

### Seguridad (diapositiva 11)

- "Todo se decide en el servidor."
- Autenticación: "Las contraseñas se guardan con bcrypt costo 12 con sal, para clientes y administradores (RNF01). La sesión va en una cookie firmada y HttpOnly; el `accountId` nunca viene de la URL (RNF03)."
- "Si alguien pide un perfil de otra cuenta recibe 404, sin revelar si existe (RF-CUE06). Los administradores están en MongoDB, separados de los clientes, y cada operación de administración verifica la sesión de administrador: 401 sin sesión, 403 si es cliente (RNF02)."
- "El login siempre calcula bcrypt, aunque el correo no exista, para que el tiempo de respuesta no revele qué correos están registrados."
- Privilegios: "Las credenciales solo están en `.env`, que git ignora (RNF16). La aplicación se conecta con un usuario de privilegios mínimos: en PostgreSQL `cineconecta_app` tiene `SELECT`, `INSERT` y `UPDATE` donde hace falta, sin `DELETE` ni cambios de estructura; en MongoDB un rol propio que no puede borrar colecciones, cambiar validadores ni crear usuarios. El usuario dueño y root solo los usan los scripts de carga (RNF17)."
- Mostrar en el cliente de PostgreSQL:

  ```sql
  SET ROLE cineconecta_app;
  DELETE FROM payments;        -- permission denied
  RESET ROLE;
  SELECT email, passwordHash FROM accounts LIMIT 3;   -- solo hashes $2b$12$...
  ```

- Archivos: `accounts/views.py`, `sql/postgres/07_usuario_app.sql`, `scripts/mongo_usuarios.js`, `scripts/semilla_admin.py`.

### Demo

- **Paso 2, perfil de carla:** Perfiles, crear `Carla` con clasificación 16, Seleccionar. "La cabecera muestra el perfil; la sesión guarda el perfil elegido y cada pantalla lo vuelve a verificar contra PostgreSQL."
- **Historial (cierre del flujo):** Planes, "Ver el historial": la suscripción de carla con su pago (RF-CUE05).
- **Rechazo por máximo de perfiles:** entrar con `diego@prueba.com` (Premium, 5 de 5), crear `Extra`: 409 "Su plan permite 5 perfiles activos y ya tiene 5". "El conteo se hace con la fila de la cuenta bloqueada."
- **Registro en vivo** antes de la concurrencia: Crear cuenta con `prueba.concurrencia@prueba.com`. "Si el correo ya existe responde 409, y el índice `ux_accounts_email_ci` no distingue mayúsculas." Cerrar sesión y ceder a Jose David.

### Repartición, su diapositiva (19 y 21) y cierre

- Repartición: "Trabajamos por módulos verticales: cada uno tiene backend, pantallas, datos de prueba y un tema de la rúbrica."
- IA (24): abrir con "Usamos IA para dudas técnicas, estructuras de código y borradores; todo lo verificamos con pruebas", y dar paso a una frase de cada uno con un caso propio en que la IA se equivocó.
- Cierre (25): "Las dos bases siguen abiertas para revisar cualquier dato."

| Pregunta | Respuesta |
|---|---|
| ¿Dónde está la sal en bcrypt y qué hace el costo 12? | Dentro de los 60 caracteres del hash: `$2b$12$`, 22 de sal y 31 de hash. Costo 12 son 2^12 rondas: lento a propósito para frenar ataques de diccionario. |
| ¿Por qué 404 y no 403 con un perfil ajeno? | 403 confirmaría que el perfil existe; 404 no revela nada. |
| ¿Por qué la aplicación necesita `UPDATE` sobre `accounts`? | `SELECT ... FOR UPDATE` lo exige, aunque la aplicación nunca cambie la cuenta. |
| ¿Qué puede hacer quien robe el `.env` del servidor? | Tendría el usuario de la aplicación: puede leer y crear, pero no borrar ni cambiar la estructura. Igual habría que rotar las contraseñas. |
| ¿Qué pasa si alguien edita la cookie de sesión? | Está firmada con `SECRET_KEY`: si cambia un byte, Django la descarta y la persona queda sin sesión. |

---

## Ivan Quintero

**Diapositivas:** 4 (filas de MongoDB), 5, 7 (`contents`), 10 (MongoDB), 22. **Demo:** búsqueda y detalle de serie (paso 3), perfil Niños en el rechazo por clasificación, Compass con el catálogo.

### Qué va en cada base, lado documental (diapositiva 4)

- "El catálogo tiene tres tipos con atributos distintos: una película tiene reparto, una serie temporadas y episodios, un documental fuentes. En relacional serían una tabla por subtipo con `JOIN`, o muchas columnas vacías, y agregar un atributo exigiría `ALTER TABLE`. En MongoDB cada documento tiene solo sus campos."
- "La actividad (Mi lista, sesiones, progreso) son inserciones numerosas e independientes. Los administradores van en MongoDB porque el enunciado los pide separados de los clientes."

### Ventajas y límites de MongoDB (diapositiva 5)

- Ventajas: "Una sola colección `contents` con `$jsonSchema` y `oneOf` por tipo: la base exige los campos obligatorios de cada tipo. La serie trae temporadas y episodios embebidos: se lee completa con una consulta por `_id`. Un atributo nuevo no toca ningún documento existente (RF-CAT08)."
- Límites y cómo se tratan: "No hay llaves foráneas entre motores, así que la aplicación verifica antes de escribir y nada se borra. `$jsonSchema` no detecta números repetidos en un arreglo: lo valida `catalog/validation.py`. La búsqueda es por prefijo del título, sin ranking ni tolerancia a errores."
- Ser honesto con la búsqueda: "La expresión anclada `^prefijo` usa el índice `ix_contents_busqueda`. Buscar cualquier palabra del título necesitaría un arreglo de palabras con índice multikey o Atlas Search. La entrega previa decía prefijo de palabra; lo implementado es prefijo del título completo."

### Modelo documental (diapositiva 7, primera mitad)

- "Embebido: temporadas y episodios dentro de la serie, reparto dentro de la película, fuentes dentro del documental. Se leen siempre juntos y son pocos, lejos del límite de 16 MB."
- "Los ids `contentId` y `episodeId` son UUID v4 que genera el servidor. Retirar no borra, y `retiredEpisodeIds` con el índice único parcial impiden reutilizar un id (RF-CAT09)."
- "En la aplicación: transiciones DRAFT, PUBLISHED, RETIRED y edición optimista con `updatedAt`: si dos administradores editan a la vez, el segundo recibe 409."
- Mostrar en Compass: `contents`, la serie "La ruta del café" con sus temporadas, y la pestaña Validation. Ceder a Samuel para las colecciones de actividad.

### Índices, lado MongoDB (diapositiva 10)

- "La búsqueda paginada sobre 50 000 contenidos pasó de 66 a 4,7 ms: de `COLLSCAN` sobre 50 000 documentos a `IXSCAN` que lee 20. Con filtros, 8,4 ms, dentro del límite de 500 de RNF10."
- "El índice sigue la regla igualdad, orden, rango: `status` por igualdad, `titleSearch` para el prefijo y el orden, `_id` para desempatar la paginación y `ageRating` al final para filtrar sin leer documentos."
- Documento: `docs/resultados_mongodb.md`; se reproduce con `python -m catalog.benchmark`.

### Demo

- **Paso 3, búsqueda (con el perfil de carla):** Cartelera, escribir `la`, filtrar por Serie. "Solo salen contenidos publicados y con clasificación permitida para el perfil (16+), paginados. La búsqueda no distingue tildes porque compara contra `titleSearch` normalizado." Abrir "La ruta del café": temporadas y episodios (RF-BUS05).
- **Rechazo por clasificación (después de Samuel):** con el perfil Niños (7+) de ana, "Sombras en la noche" no aparece en la búsqueda, y su dirección directa responde 404.
- **Si hay tiempo, administración del catálogo:** en la ventana del administrador, `/catalogo/admin/`, crear un contenido (queda en DRAFT), publicarlo, agregar un atributo nuevo y retirarlo. En Compass se ve que retirar no lo borra.

### Su diapositiva (22) y preguntas

| Pregunta | Respuesta |
|---|---|
| ¿Por qué ese orden de campos en `ix_contents_busqueda`? | Igualdad, orden, rango (ESR): primero lo que se compara por igualdad, luego por lo que se ordena, al final lo que filtra por rango. |
| ¿Encuentra "café" si el título es "La ruta del café"? | No: es prefijo del título completo. Arreglo propuesto: guardar las palabras del título en un arreglo con índice multikey y buscar el prefijo ahí. |
| ¿Cómo se agrega un atributo sin migrar y quién lo valida? | El esquema permite propiedades adicionales; `validation.py` revisa que el nombre del atributo sea válido. |
| ¿Qué impide reutilizar un `episodeId` retirado? | `retiredEpisodeIds` y el índice único parcial `ux_contents_episode_id`. |
| ¿Cuándo dejaría de embeber los episodios? | Si crecieran sin límite o se editaran por separado con frecuencia. |

---

## Samuel Granda

**Diapositivas:** 7 (actividad), 8, 23. **Demo:** reproducción y Continuar viendo (pasos 4 y 5), rechazos por suscripción vencida y por clasificación, informe de consumo, caída de MongoDB si lo piden.

### Modelo documental, actividad (diapositiva 7, segunda mitad)

- "`my_list` tiene un documento por perfil y contenido, con índice único para no duplicar. `viewing_sessions` guarda un documento por reproducción y nunca se sobrescribe. `viewing_progress` guarda uno por perfil y pieza: es derivado y se puede reconstruir desde las sesiones."
- "Las cuatro colecciones de actividad y `admins` también tienen validador `$jsonSchema`."

### Integración entre bases (diapositiva 8)

- "Las referencias van en un solo sentido: MongoDB guarda `profileId`, `accountId`, `planIdAtStart` y `subscriptionIdAtStart`; PostgreSQL no guarda nada de MongoDB."
- "Antes de reproducir se consultan las dos bases: PostgreSQL dice si hay suscripción vigente, si el perfil está activo y pertenece a la cuenta, y su clasificación máxima. MongoDB dice si el contenido está publicado, su clasificación y si el episodio existe. Si algo falla responde 403 con el motivo, o 422 (RNF06)."
- "Los datos duplicados son copias que no cambian, como `planIdAtStart`, que es un hecho histórico. El progreso se reconstruye con `conciliar_progreso_perfil` (RNF07)."
- "Si una base está caída la aplicación responde 503 con un mensaje, sin escrituras a medias. Una reproducción abandonada la cierra el servicio `viewing-cleanup` a los 30 minutos sin eventos (RNF08)."
- "Los perfiles se desactivan y los contenidos se retiran, nunca se borran: así ninguna referencia queda huérfana."
- Archivos: `viewing/services.py`, `docs/manejo-fallos-rnf08.md`.

### Demo

- **Paso 4, reproducción (carla):** en "La ruta del café", "▶ Ver" en un episodio, Pausar, Saltar a un segundo y Reanudar. En Compass, `viewing_sessions`: "`watchedSeconds` suma solo los tramos reproducidos, no el salto; `planIdAtStart` es el del plan Estándar."
- **Paso 5, Continuar viendo:** salir sin finalizar y abrir Continuar viendo: el episodio con su posición, el más reciente primero. "Al llegar al 90 % se marca completado y sale de la lista."
- **Rechazo por suscripción vencida:** `bruno@prueba.com`, perfil Bruno. La Cartelera responde 403. En Mi lista, agregar "El páramo infinito" y "▶ Reproducir": 403 por suscripción vencida. "La vigencia se lee de PostgreSQL antes de crear la sesión en MongoDB."
- **Rechazo por clasificación:** `ana@prueba.com`, perfil Ana (18+), abrir "Sombras en la noche". En otra pestaña bajar Ana a 12 y volver a "▶ Reproducir": 403 por clasificación. "La clasificación se lee en el servidor en cada reproducción, nunca del navegador." Volver a poner Ana en 18 y ceder a Ivan para el perfil Niños.
- **Informe de consumo (ventana del administrador):** desde `2026-09-01` hasta hoy. "Minutos y perfiles distintos por plan vigente al iniciar cada sesión y por tipo de contenido. Agrupa en `viewing_sessions` con `$addToSet` de `profileId` y toma los nombres de plan de PostgreSQL: combina las dos bases. ana y diego aparecen en dos planes por sus sesiones históricas." Exportar a CSV.
- **Si piden la caída:** `docker compose stop mongo`, abrir Mi lista: 503 con mensaje controlado; `docker compose start mongo`.

### Su diapositiva (23) y preguntas

| Pregunta | Respuesta |
|---|---|
| ¿Qué pasa si MongoDB cae entre insertar la sesión y actualizar el progreso? | Queda la sesión sin el progreso actualizado; `conciliar_progreso_perfil` lo reconstruye desde la última sesión. |
| ¿Por qué el salto no suma a `watchedSeconds`? | Porque solo cuenta tiempo reproducido; el salto cambia la posición, no el tiempo visto. |
| Si se desactiva un perfil, ¿qué pasa con su actividad? | Conserva sesiones y Mi lista; solo deja de poder reproducir. |
| ¿Qué plan usa el informe si la sesión empezó antes de un cambio de plan? | `planIdAtStart`, el vigente al iniciar. Es un hecho histórico y evita buscar la suscripción por fecha en cada sesión. |
| ¿Qué hace `viewing-cleanup` con una pestaña cerrada? | Cierra la sesión a los 30 minutos sin eventos, con la última posición y sin marcarla completada. |

---

## Antes del día

1. Ensayar una vez el flujo completo en el orden de [guion-sustentacion.md](guion-sustentacion.md), con `docker compose down -v` antes.
2. Cada uno lee las notas de su diapositiva (`N` en el visor) y prepara un caso propio de la reflexión sobre IA (`docs/entrega-previa.md`, sección 4).
3. Tener a mano el `.env` con las variables nuevas de `.env.example`; sin ellas la aplicación no conecta con los usuarios de privilegios mínimos.
