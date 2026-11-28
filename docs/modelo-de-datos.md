# Modelo de datos de CineConecta

Este documento describe el modelo de datos completo del proyecto: un MER global en notación de Barker y su adecuación a los dos motores que exige el enunciado, PostgreSQL para cuentas, perfiles, planes, suscripciones y pagos, y MongoDB para el catálogo, Mi lista, la actividad de visualización y los administradores.

## 1. MER global en notación de Barker

![MER global en notación de Barker](modelo-datos/mer-barker.png)

El diagrama se genera con `docs/modelo-datos/mer_barker.py`, que escribe `mer-barker.svg`. La imagen `mer-barker.png` es la exportación de ese SVG.

Cómo se lee:

- `#` marca el identificador único, `*` un atributo obligatorio y `o` uno opcional. `[ ]` indica un atributo multivaluado.
- La mitad de la línea que sale de una entidad es continua si esa entidad debe participar en la relación y punteada si puede participar. La pata de gallo indica muchos.
- La barra que cruza la línea indica que la relación forma parte del identificador de la entidad: un ítem de Mi lista se identifica por su perfil y su contenido, y una temporada por su serie y su número.
- MOVIE, SERIES y DOCUMENTARY son subtipos de CONTENT y por eso se dibujan dentro de su caja.
- Las líneas naranjas son las relaciones que cruzan de una base a la otra. No existe llave foránea entre motores, así que la aplicación las verifica.

El MER es uno solo porque el negocio es uno solo. La separación en dos motores es una decisión de implementación que se toma después, entidad por entidad.

## 2. Modelo relacional (PostgreSQL)

Se conserva el modelo suministrado en el anexo del enunciado, sin cambios estructurales: las mismas cinco tablas, columnas, tipos y claves.

- `accounts`: accountId (PK), fullName, email, passwordHash, createdAt. Índice único `ux_accounts_email_ci` sobre `LOWER(email)`.
- `profiles`: profileId (PK), accountId (FK a accounts), name, maxAgeRating, isActive. Índice único `ux_profiles_name_ci` sobre `(accountId, LOWER(name))`.
- `plans`: planId (PK), name (única), price, maxProfiles.
- `subscriptions`: subscriptionId (PK), accountId (FK a accounts), planId (FK a plans), startsAt, endsAt.
- `payments`: paymentId (PK), subscriptionId (FK y única), paidAt, amount, reference (única).

El anexo está en tipos de Oracle. En PostgreSQL se usan los equivalentes: `VARCHAR2(n)` pasa a `VARCHAR(n)` y `NUMBER(12,2)` a `NUMERIC(12,2)`. `TIMESTAMP` se mantiene y siempre se guarda en UTC.

### Objetos agregados

El enunciado permite agregar restricciones, índices, vistas y procedimientos. Estos son los que necesita el modelo y la regla de negocio que respalda cada uno:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Una cuenta no puede tener dos suscripciones con periodos superpuestos.
-- El rango [) incluye el inicio y excluye el fin, igual que la regla de vigencia.
ALTER TABLE subscriptions ADD CONSTRAINT ex_subs_no_overlap
  EXCLUDE USING gist (accountId WITH =, tsrange(startsAt, endsAt, '[)') WITH &&);

ALTER TABLE subscriptions ADD CONSTRAINT ck_subs_period CHECK (endsAt > startsAt);
ALTER TABLE profiles ADD CONSTRAINT ck_profiles_isactive CHECK (isActive IN ('0', '1'));
ALTER TABLE profiles ADD CONSTRAINT ck_profiles_maxage CHECK (maxAgeRating IN (0, 7, 12, 16, 18));
ALTER TABLE plans ADD CONSTRAINT ck_plans_price CHECK (price > 0);
ALTER TABLE plans ADD CONSTRAINT ck_plans_maxprofiles CHECK (maxProfiles >= 1);
ALTER TABLE payments ADD CONSTRAINT ck_payments_amount CHECK (amount > 0);

-- Historial y suscripción vigente de una cuenta
CREATE INDEX ix_subs_account_start ON subscriptions (accountId, startsAt DESC);
-- Informe de ingresos por plan, filtrado por fecha de pago
CREATE INDEX ix_payments_paidat ON payments (paidAt);
CREATE INDEX ix_subs_plan ON subscriptions (planId);
-- Conteo de perfiles activos de una cuenta
CREATE INDEX ix_profiles_account_active ON profiles (accountId) WHERE isActive = '1';
```

Estas sentencias están en `sql/postgres/01_esquema.sql` y se probaron contra PostgreSQL 18 el 17-11-2026: `04_casos_invalidos.sql` comprueba cada restricción. Catálogo completo en `docs/catalogo-objetos-relacional.md`; medición del índice de pagos en `docs/comparacion-indices-postgres.md`.

### Reglas que se resuelven con transacciones

- Pago y suscripción: los dos `INSERT` van en una sola transacción. La columna única `payments.subscriptionId` garantiza a lo sumo un pago por suscripción y la transacción garantiza que no exista una suscripción sin pago. Juntas dan el exactamente un pago que pide el enunciado.
- Dos contrataciones simultáneas: la transacción bloquea primero la fila de la cuenta con `SELECT ... FOR UPDATE`, así la segunda solicitud espera y luego encuentra la suscripción vigente. Si aun así llegara a insertar, `ex_subs_no_overlap` la rechaza.
- Máximo de perfiles: la creación de un perfil bloquea la misma fila de la cuenta, cuenta los activos y solo entonces inserta. Dos creaciones simultáneas no pueden pasar el límite.
- Los perfiles y las cuentas nunca se borran. Un perfil se desactiva con `isActive = '0'`, y por eso las referencias que MongoDB guarda hacia ellos nunca quedan huérfanas.

## 3. Modelo documental (MongoDB)

Cinco colecciones. Los identificadores de contenido, episodio y sesión son UUID v4 generados por el servidor, lo que impide que se reutilicen.

### contents

Un documento por contenido. El campo `type` distingue el subtipo y cada subtipo tiene sus propios campos. `_id` es el identificador estable del contenido.

```json
{
  "_id": "0b9f6c1e-7d2a-4c58-9a51-3f6f0c2d8e11",
  "type": "SERIES",
  "title": "La ruta del café",
  "synopsis": "Tres generaciones de una familia caficultora.",
  "releaseYear": 2023,
  "genres": ["Drama"],
  "productionCountries": ["CO"],
  "audioLanguages": ["es"],
  "subtitleLanguages": ["es", "en"],
  "ageRating": 12,
  "coverUrl": "https://cdn.cineconecta.example/portadas/ruta-cafe.jpg",
  "status": "PUBLISHED",
  "createdAt": "2026-10-01T15:00:00Z",
  "publishedAt": "2026-10-02T15:00:00Z",
  "seasons": [
    {
      "seasonNumber": 1,
      "description": "La cosecha",
      "episodes": [
        {
          "episodeId": "5c0e2a44-91b7-4f0d-8c3a-2b7d6e9f1a20",
          "episodeNumber": 1,
          "title": "Semilla",
          "synopsis": "La familia recibe una oferta por la finca.",
          "durationMinutes": 48
        }
      ]
    }
  ]
}
```

Una película no tiene `seasons` y agrega `durationMinutes`, `directors` y `cast`, donde el personaje es opcional:

```json
{
  "type": "MOVIE",
  "durationMinutes": 112,
  "directors": ["Laura Mejía"],
  "cast": [
    { "actorName": "Andrés Parra", "characterName": "El inspector" },
    { "actorName": "Marcela Mar" }
  ]
}
```

Un documental agrega `durationMinutes`, `directors`, `topics` y, cuando corresponda, `interviewees` y `participatingSources`:

```json
{
  "type": "DOCUMENTARY",
  "durationMinutes": 75,
  "directors": ["Simón Hernández"],
  "topics": ["Páramos", "Agua"],
  "interviewees": ["Brigitte Baptiste"],
  "participatingSources": [{ "name": "Instituto Humboldt", "kind": "INSTITUCION" }]
}
```

Decisiones:

- Temporadas y episodios van embebidos en la serie. Siempre se consultan junto con ella, su cantidad está acotada y solo los cambia el administrador. Abrir una serie es una sola lectura.
- Géneros, países, idiomas, dirección, reparto, temas y entrevistados son arreglos dentro del documento. En un modelo relacional cada uno sería una tabla adicional.
- Retirar un contenido cambia `status` a `RETIRED` y registra `retiredAt`. El documento no se borra, así las referencias históricas siguen resolviéndose y el `_id` no queda libre.
- La unicidad de `seasonNumber` dentro de la serie y de `episodeNumber` dentro de la temporada la valida la aplicación antes de guardar. Como todo está en un solo documento, la escritura es atómica.

Validación: la colección usa `$jsonSchema`. Exige los campos comunes y, según `type`, los del subtipo. No prohíbe campos adicionales, así que un atributo nuevo no obliga a migrar los documentos existentes.

```js
db.createCollection("contents", { validator: { $jsonSchema: {
  bsonType: "object",
  required: ["_id", "type", "title", "synopsis", "releaseYear", "genres", "productionCountries",
             "audioLanguages", "ageRating", "coverUrl", "status", "createdAt"],
  properties: {
    type: { enum: ["MOVIE", "SERIES", "DOCUMENTARY"] },
    status: { enum: ["DRAFT", "PUBLISHED", "RETIRED"] },
    ageRating: { enum: [0, 7, 12, 16, 18] },
    genres: { bsonType: "array", minItems: 1 }
  },
  oneOf: [
    { properties: { type: { enum: ["MOVIE"] } }, required: ["durationMinutes", "directors", "cast"] },
    { properties: { type: { enum: ["SERIES"] } }, required: ["seasons"] },
    { properties: { type: { enum: ["DOCUMENTARY"] } }, required: ["durationMinutes", "directors", "topics"] }
  ]
} } })
```

Índices (los crea `python -m catalog.setup_db`): `ix_contents_busqueda` `{ status: 1, titleSearch: 1, _id: 1, ageRating: 1 }` para la búsqueda por prefijo del título normalizado, `ix_contents_navegacion` `{ status: 1, type: 1, releaseYear: -1 }` para navegar el catálogo con filtros, `{ genres: 1 }` y `{ audioLanguages: 1 }` para esos dos filtros, y el único parcial `ux_contents_episode_id` sobre `seasons.episodes.episodeId`. Un índice compuesto no puede incluir dos arreglos, por eso los filtros multikey van separados. Se descartó el índice de texto que se propuso al principio porque solo encuentra palabras completas, no prefijos. Detalle y mediciones en `docs/modelo_documental.md` y `docs/resultados_mongodb.md`.

### my_list

Un documento por cada contenido guardado por un perfil.

```json
{ "profileId": 14, "contentId": "0b9f6c1e-7d2a-4c58-9a51-3f6f0c2d8e11", "addedAt": "2026-11-10T20:15:00Z" }
```

El índice único `{ profileId: 1, contentId: 1 }` impide duplicados desde la base. No se copia el título ni el estado del contenido: al listar se consulta `contents`, y así un contenido retirado se distingue sin riesgo de datos desactualizados.

### viewing_sessions

Un documento por cada sesión de reproducción. Es el histórico: cada reproducción crea un documento nuevo y, una vez cerrada la sesión, no se vuelve a modificar.

```json
{
  "_id": "a3d1f7b2-6e4c-4b19-8f0a-9c2e5d7b1f33",
  "profileId": 14,
  "accountId": 6,
  "contentId": "0b9f6c1e-7d2a-4c58-9a51-3f6f0c2d8e11",
  "episodeId": "5c0e2a44-91b7-4f0d-8c3a-2b7d6e9f1a20",
  "contentType": "SERIES",
  "subscriptionIdAtStart": 31,
  "planIdAtStart": 2,
  "startedAt": "2026-11-12T01:00:00Z",
  "endedAt": "2026-11-12T01:40:00Z",
  "state": "ENDED",
  "lastEventAt": "2026-11-12T01:40:00Z",
  "watchedSeconds": 2100,
  "lastPositionSeconds": 2700,
  "durationSeconds": 2880,
  "completed": true
}
```

`episodeId` es nulo en películas y documentales. `watchedSeconds` se acumula solo mientras el estado es `PLAYING`, por eso un salto con el control de avance mueve `lastPositionSeconds` pero no suma tiempo visto.

Índices (los crea `asegurar_indices()` en `viewing/services.py`): `{ startedAt: 1, planIdAtStart: 1, contentType: 1 }` para el informe de consumo y `{ profileId: 1, startedAt: -1 }` para el historial de un perfil.

### viewing_progress

Un documento por perfil y pieza reproducible (película, documental o episodio). Guarda el estado actual que necesita Continuar viendo.

```json
{
  "profileId": 14,
  "contentId": "0b9f6c1e-7d2a-4c58-9a51-3f6f0c2d8e11",
  "episodeId": "5c0e2a44-91b7-4f0d-8c3a-2b7d6e9f1a20",
  "contentType": "SERIES",
  "lastPositionSeconds": 2700,
  "durationSeconds": 2880,
  "completed": true,
  "completedAt": "2026-11-12T01:40:00Z",
  "lastActivityAt": "2026-11-12T01:40:00Z",
  "lastSessionId": "a3d1f7b2-6e4c-4b19-8f0a-9c2e5d7b1f33"
}
```

Está separado de las sesiones porque responden preguntas distintas. Las sesiones son muchas por contenido y no cambian; el progreso es uno solo y se sobrescribe. Sin esta colección, Continuar viendo tendría que recorrer todas las sesiones del perfil cada vez. Es un dato derivado: si quedara desactualizado se reconstruye a partir de la última sesión.

Índices (los crea `asegurar_indices()` en `viewing/services.py`): único `{ profileId: 1, contentId: 1, episodeId: 1 }` y `{ profileId: 1, completed: 1, lastActivityAt: -1 }` para Continuar viendo.

### Validadores de las colecciones de visualización

Las colecciones `my_list`, `viewing_sessions` y `viewing_progress` utilizan validadores `$jsonSchema` definidos en `scripts/aplicar_validadores_mongo.py`. Se aplican con `validationLevel: "strict"` y `validationAction: "error"`, de modo que MongoDB rechaza inserciones y actualizaciones inválidas con el código 121.

| Colección | Campos obligatorios | Restricciones principales |
| --- | --- | --- |
| `my_list` | `profileId`, `contentId`, `addedAt` | Perfil entero positivo, contenido string y fecha BSON date. |
| `viewing_sessions` | `_id`, `profileId`, `accountId`, `contentId`, `episodeId`, `contentType`, `subscriptionIdAtStart`, `planIdAtStart`, `startedAt`, `endedAt`, `state`, `lastEventAt`, `watchedSeconds`, `lastPositionSeconds`, `durationSeconds`, `completed` | Identificadores relacionales enteros positivos, segundos enteros no negativos, estados PLAYING, PAUSED o ENDED y completado booleano. |
| `viewing_progress` | `profileId`, `contentId`, `episodeId`, `contentType`, `lastPositionSeconds`, `durationSeconds`, `completed`, `completedAt`, `lastActivityAt`, `lastSessionId` | Perfil entero positivo, segundos enteros no negativos, completado booleano y última sesión string. |

Los enteros admiten los tipos BSON `int` y `long`. Los identificadores de contenido y sesión son strings. `contentType` admite MOVIE, SERIES y DOCUMENTARY. `episodeId` admite string o null; `endedAt` y `completedAt` admiten date o null. En sesiones, `completedAt` es opcional; en progreso es obligatorio aunque puede ser null. Las demás fechas son BSON date, no strings ISO. Se permiten campos adicionales. Los índices únicos existentes se conservan.

Los validadores comprueban la estructura de cada documento, pero no sustituyen las verificaciones de existencia de referencias entre PostgreSQL y MongoDB ni las reglas de autorización y transición de estados de la aplicación.

#### Instalación y verificación

Con los servicios Docker activos, ejecutar desde la raíz del repositorio:

```bash
docker compose exec -T web sh -c "python manage.py shell < scripts/aplicar_validadores_mongo.py"
docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_validadores_mongo.py"
```

El script de instalación comprueba los documentos existentes antes de aplicar los validadores. Crea las colecciones ausentes o actualiza las existentes mediante `collMod`, sin eliminar documentos. Puede ejecutarse nuevamente; si detecta documentos incompatibles en la comprobación previa, interrumpe el proceso. En Docker lo ejecuta el servicio `semillas` en cada `docker compose up`, después de cargar las sesiones históricas.

#### Resultados de pruebas

Se verificaron los tres validadores activos en MongoDB, con 56 casos de inserción y actualización: 5 inserciones válidas y 51 rechazos esperados por campos ausentes, tipos incorrectos, valores fuera del dominio o cantidades negativas. Los documentos temporales se eliminaron al finalizar.

También se ejecutaron 66 casos de regresión distribuidos entre Mi lista (9), autorización (12), reproducción (12), Continuar viendo (7), reporte de consumo y CSV (10), conciliación (6), fallos simulados de bases de datos (5) y sesiones inactivas (5). Todos pasaron. La conciliación se verificó con colecciones simuladas en memoria. Los scripts de reporte de consumo y sesiones inactivas se ajustaron para que sus documentos temporales cumplieran los nuevos esquemas, sin modificar la lógica de negocio.

### admins

```json
{ "email": "admin@cineconecta.example", "passwordHash": "<hash bcrypt o argon2id>", "role": "ADMIN", "createdAt": "2026-10-01T15:00:00Z" }
```

Índice único sobre `email`. Es independiente de `accounts`: un administrador no tiene suscripción ni perfiles.

### Consultas que justifican el diseño

Búsqueda paginada desde un perfil, donde `maxAgeRating` se lee de PostgreSQL:

```js
// q normalizado (minúscula, sin tildes) y escapado: búsqueda por prefijo que usa ix_contents_busqueda
db.contents.find({ status: "PUBLISHED", ageRating: { $lte: maxAgeRating },
                   titleSearch: { $regex: "^" + q }, type: "SERIES", genres: "Drama",
                   audioLanguages: "es", releaseYear: 2023 })
           .sort({ titleSearch: 1, _id: 1 })
           .skip((page - 1) * pageSize).limit(pageSize)
```

Continuar viendo. La aplicación descarta después los contenidos retirados:

```js
db.viewing_progress.find({ profileId: 14, completed: false }).sort({ lastActivityAt: -1 })
```

Mi lista con el estado actual de cada contenido:

```js
db.my_list.aggregate([
  { $match: { profileId: 14 } },
  { $sort: { addedAt: -1 } },
  { $lookup: { from: "contents", localField: "contentId", foreignField: "_id", as: "content" } }
])
```

Informe de consumo por plan y tipo de contenido. El nombre de cada plan se completa después con una consulta a PostgreSQL:

```js
db.viewing_sessions.aggregate([
  { $match: { startedAt: { $gte: from, $lt: to } } },
  { $group: { _id: { planId: "$planIdAtStart", contentType: "$contentType" },
              seconds: { $sum: "$watchedSeconds" }, profiles: { $addToSet: "$profileId" } } },
  { $project: { minutes: { $divide: ["$seconds", 60] }, distinctProfiles: { $size: "$profiles" } } }
])
```

## 4. Integración entre las dos bases

Identificadores. Las referencias van en un solo sentido: los documentos de MongoDB guardan claves enteras de PostgreSQL (`profileId`, `accountId`, `subscriptionIdAtStart`, `planIdAtStart`). PostgreSQL no guarda ningún identificador de MongoDB, y por eso el modelo relacional no cambia.

Verificación. Antes de escribir en MongoDB, la aplicación consulta en PostgreSQL que el perfil exista, esté activo y pertenezca a la cuenta autenticada. Para autorizar una reproducción lee además la suscripción vigente y el `maxAgeRating` del perfil, y luego revisa en MongoDB que el contenido esté publicado y permitido.

Datos duplicados. Son pocos y están solo en las colecciones de actividad:

- `accountId`: evita consultar PostgreSQL en cada pausa o avance para comprobar que la sesión es de la cuenta. Un perfil nunca cambia de cuenta, así que no puede quedar inconsistente.
- `subscriptionIdAtStart` y `planIdAtStart`: el informe debe usar el plan vigente al iniciar la sesión. Es un hecho histórico que no cambia y guardarlo evita buscar, para cada sesión, qué suscripción cubría esa fecha. `subscriptionIdAtStart` permite comprobar el dato contra PostgreSQL.
- `contentType` y `durationSeconds`: copia de datos del contenido en el momento de reproducir, para agrupar el informe y calcular el 90 % sin leer `contents`.

Fallos. Ninguna operación escribe en las dos bases a la vez: contratar, crear o desactivar perfiles solo escriben en PostgreSQL, y el catálogo, Mi lista y la reproducción solo escriben en MongoDB después de leer PostgreSQL. No se necesita una transacción entre motores ni se supone que una confirme o revierta a la otra. Si la base que se debe leer o escribir no responde, la operación se rechaza sin dejar nada a medias. Dentro de MongoDB se escribe primero la sesión y después el progreso, que se puede reconstruir.

### Conciliación de progreso de reproducción (RNF07)

La aplicación cuenta con la función `conciliar_progreso_perfil()`, ubicada en `viewing/services.py`, para detectar y corregir diferencias entre `viewing_sessions` y `viewing_progress`.

`viewing_sessions` conserva el historial de reproducción y se utiliza como fuente para recuperar el estado del progreso. `viewing_progress` almacena la última posición de cada película, documental o episodio por perfil.

La conciliación permite:

- Reconstruir un progreso que no existe.
- Actualizar un progreso desactualizado.
- Conservar un progreso más reciente.
- Evitar registros duplicados.
- Mantener intacto el historial de sesiones.

La función admite dos modos:

- `aplicar=False`: revisa las diferencias sin modificar documentos.
- `aplicar=True`: aplica las correcciones identificadas.

La conciliación es una operación independiente; no se ejecuta automáticamente después de cada reproducción. Puede utilizarse cuando se detectan inconsistencias entre las colecciones.

La implementación fue verificada mediante seis pruebas aisladas con colecciones simuladas en memoria, sin modificar datos reales.

## 5. Cómo se adecuó el MER a cada motor

A PostgreSQL van las entidades con estructura fija, relaciones obligatorias y reglas que necesitan transacciones y restricciones: ACCOUNT, PROFILE, PLAN, SUBSCRIPTION y PAYMENT. Cada entidad es una tabla, cada relación de uno a muchos es una llave foránea en el lado de muchos y la relación uno a uno entre suscripción y pago es una llave foránea única.

A MongoDB van las entidades de estructura variable o de gran volumen de escrituras. La transformación sigue cuatro reglas:

- Supertipo y subtipos: CONTENT con MOVIE, SERIES y DOCUMENTARY es una sola colección con el campo `type`. En relacional harían falta una tabla por subtipo o muchas columnas vacías.
- Entidades que solo existen dentro de otra: SEASON y EPISODE se embeben en su serie.
- Atributos multivaluados: se guardan como arreglos.
- Entidades que crecen sin límite o se consultan por su cuenta: MY LIST ITEM, VIEWING SESSION y VIEWING PROGRESS son colecciones propias que referencian al contenido por su identificador.

Las relaciones que en el MER cruzan de un motor al otro se convierten en campos con la clave de PostgreSQL dentro del documento, verificados por la aplicación.
