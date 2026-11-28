**CineConecta: Entrega previa a la sustentación**  
 Sistemas Intensivos en Datos 2 · Universidad ICESI · Semestre 2026-2

**Equipo:** Ivan Andres Quintero Sanchez (A00406783), Maria Juliana Marin Shek (A00405603), Jose David Rodriguez Pinilla (A00407151), Samuel Steban Granda Muñoz  
(A00407614)  **Fecha de entrega:**25/11/2026  
 **Repositorio:** https\://github.com/JOSED235/ProyectoSID2Backyardigans.git

---

### **1\. Justificación de la adecuación de MongoDB al caso**

#### **1.1 Qué datos van en cada base**

| Dato | Motor | Razón |
| ----- | ----- | ----- |
| Cuentas, perfiles, planes, suscripciones, pagos | PostgreSQL | Relaciones fijas, restricciones (correo único, nombre de perfil único por cuenta, períodos sin superposición) y transacciones ACID entre pago y suscripción. |
| Catálogo: películas, series, documentales | MongoDB | Cada tipo tiene atributos distintos y el catálogo evoluciona. |
| Mi lista, sesiones de visualización, progreso | MongoDB | Registros por evento, de alto volumen y con escritura continua. |
| Usuarios administrativos | MongoDB | Lo exige el enunciado; son independientes de las cuentas de clientes. |

#### **1.2 Por qué el catálogo encaja en un modelo documental**

1. **Contenidos heterogéneos.** La película tiene duración, dirección y reparto. La serie tiene temporadas y episodios. El documental tiene temas, entrevistados y fuentes. En tablas serían muchas columnas vacías o varias tablas unidas por JOIN.  
2. **Evolución sin migración.** Un atributo nuevo se escribe solo en los documentos nuevos; los existentes siguen siendo válidos porque el validador permite campos adicionales.  
3. **Datos que se leen juntos.** Al abrir una serie se muestran sus temporadas y episodios. Van embebidos en un solo documento, así que basta una lectura, sin JOIN.  
4. **Validación por tipo.** Un `$jsonSchema` con una rama por tipo exige los campos propios de cada uno.  
5. **Escala de la actividad.** Las reproducciones son inserciones independientes y numerosas, un patrón que MongoDB maneja bien.

#### **1.3 Ventajas**

* Esquema flexible y con validación.  
* Lectura de una serie completa en una consulta.  
* Modelo cercano a los objetos de la aplicación.  
* Buen encaje con datos de actividad de alto volumen.

#### **1.4 Limitaciones y cómo se tratan**

| Limitación | Tratamiento |
| ----- | ----- |
| No hay llaves foráneas ni transacciones entre MongoDB y PostgreSQL. | La aplicación verifica las referencias cruzadas antes de escribir y define qué pasa si cae un motor. |
| `$jsonSchema` no puede impedir números de temporada o episodio repetidos dentro de un arreglo. | Esa regla se valida en la aplicación y tiene pruebas. |
| La búsqueda es por prefijo de palabra, sin ranking ni tolerancia a errores de tipeo. | Suficiente para el alcance; como mejora, Atlas Search. |
| Los episodios embebidos hacen que editar una temporada reescriba el arreglo. | Las ediciones son poco frecuentes frente a las lecturas; hay un índice parcial por `episodeId`. |
| Sin JOIN, los informes que mezclan planes y consumo se unen en la aplicación. | Cada sesión guarda el plan vigente al iniciar. |
| Dos fuentes de verdad pueden desalinearse. | Los perfiles se desactivan, no se borran. |

---

### **2\. Modelo de datos de MongoDB**

**2.1 Colecciones**

| Colección | Propósito | Responsable |
| :---- | :---- | :---- |
| contents | Catálogo (los tres tipos) | Ivan |
| my\_list | Mi lista por perfil | Samuel |
| viewing\_sessions | Una sesión por reproducción (solo inserción) | Samuel |
| viewing\_progress | Progreso actual por perfil y contenido o episodio | Samuel |
| admins | Usuarios administrativos, independientes de las cuentas de clientes | Juliana |

**2.2 Documentos embebidos y referencias**

* **Embebidos:** las temporadas y los episodios dentro del documento de la serie; el reparto dentro de la película; las fuentes participantes dentro del documental. Se leen siempre junto con su contenido y son pocos (muy por debajo del límite de 16 MB por documento).  
* **Referencias:** el contentId de un contenido se guarda como su \_id. contentId y episodeId (UUID v4 en texto) enlazan my\_list, viewing\_sessions y viewing\_progress con contents. accountId y profileId (enteros de PostgreSQL) enlazan las colecciones de actividad con la base relacional. MongoDB no verifica estas referencias; la aplicación las comprueba antes de escribir.  
* **Datos duplicados a propósito.** Son hechos históricos, datos que no cambian o campos derivados que la aplicación mantiene, así que no pueden quedar inconsistentes:

| Dato | Dónde | Por qué se duplica | Cómo se mantiene correcto |
| :---- | :---- | :---- | :---- |
| planIdAtStart y subscriptionIdAtStart | viewing\_sessions | El informe de consumo agrupa por el plan vigente al iniciar la sesión. Así no hay que buscar qué suscripción cubría cada fecha | No cambia una vez escrito. subscriptionIdAtStart permite comprobarlo contra PostgreSQL |
| accountId | viewing\_sessions | Comprobar en cada pausa o salto que la sesión es de la cuenta, sin consultar PostgreSQL | Un perfil nunca cambia de cuenta |
| contentType y durationSeconds | viewing\_sessions y viewing\_progress | Agrupar el informe por tipo y calcular el 90 % visto sin leer contents | Es una copia del momento de reproducir y no se actualiza |
| viewing\_progress completo | colección derivada | Continuar viendo lee un documento por pieza en vez de recorrer todas las sesiones | Se reconstruye desde la última sesión con conciliar\_progreso\_perfil() (RNF07) |
| titleSearch | contents | Búsqueda por prefijo sin tildes ni mayúsculas | La aplicación lo recalcula en cada escritura del título. setup\_db lo rellena en documentos antiguos |

my\_list no copia ni el título ni el estado del contenido. Al listar se consulta contents, y así un contenido retirado se muestra como no disponible.

**2.3 Validaciones**

* **En la base (colección contents):** \$jsonSchema con oneOf por tipo (MOVIE, SERIES, DOCUMENTARY). Exige los campos comunes y los propios de cada tipo, restringe valores (clasificación 0, 7, 12, 16, 18; URL https; idiomas y países en ISO) y permite atributos adicionales, de modo que agregar un atributo no obliga a migrar los documentos existentes.  
* **En la aplicación:** números de temporada y de episodio repetidos (que \$jsonSchema no puede expresar), episodeId repetido dentro de la serie, año de estreno máximo, nombres de atributos nuevos sin \$ ni punto, transiciones de estado válidas (DRAFT → PUBLISHED → RETIRED; un contenido retirado no se modifica ni se vuelve a publicar) y una serie solo se publica si tiene al menos un episodio. Los errores se devuelven como 400 con \[{field, reason}\].  
* **Concurrencia entre administradores:** cada edición se escribe con la condición updatedAt igual al valor leído. Si otro administrador cambió el documento, se responde 409\.  
* **Retiro lógico:** retirar un contenido cambia status a RETIRED; el documento no se borra, y como el contentId es el \_id, MongoDB impide reutilizarlo (409). Las referencias históricas siguen resolviéndose.

**2.4 Índices**

| Colección | Índice | Claves | Consulta que atiende |
| :---- | :---- | :---- | :---- |
| contents | \_id\_ (único, de MongoDB) | \_id (= contentId) | Búsqueda por identificador. Impide reutilizar un id retirado (409) |
| contents | ix\_contents\_busqueda | status, titleSearch, \_id, ageRating | Búsqueda por prefijo de título, solo publicados, paginada y filtrada por clasificación (RF-BUS01, 03, 04). Sigue la regla igualdad, orden y rango |
| contents | ix\_contents\_navegacion | status, type, releaseYear \-1 | Navegación con filtros de tipo y año (RF-BUS02) |
| contents | ix\_contents\_generos | genres (multikey) | Filtro por género |
| contents | ix\_contents\_audio | audioLanguages (multikey) | Filtro por idioma de audio (va aparte: un índice compuesto no admite dos arreglos) |
| contents | ux\_contents\_episode\_id (único, parcial) | seasons.episodes.episodeId | Un episodeId no se repite entre contenidos (RF-CAT09). También localiza el episodio al autorizar una reproducción |
| my\_list | único | profileId, contentId | Impide agregar dos veces el mismo contenido (RF-VIS01) y lista Mi lista del perfil |
| viewing\_sessions | compuesto | startedAt, planIdAtStart, contentType | Informe de consumo por rango de fechas, plan y tipo (RF-ADM04) |
| viewing\_sessions | compuesto | profileId, startedAt \-1 | Historial de un perfil y conciliación |
| viewing\_progress | único | profileId, contentId, episodeId | Un solo progreso por pieza reproducible |
| viewing\_progress | compuesto | profileId, completed, lastActivityAt \-1 | Continuar viendo: lo no terminado, del más reciente al más antiguo |
| admins | único (propuesto) | email | Login de administradores (RF-ADM01) |

Los índices de contents los crea python \-m catalog.setup\_db y los de actividad, asegurar\_indices() en viewing/services.py. La colección admins está en diseño: su índice es el propuesto.

**Comparación antes y después de un índice**

Pendiente de ejecución: se completará con los resultados de docs/resultados\_mongodb.md. Se medirá la búsqueda por prefijo de título sobre contents, sin y con el índice ix\_contents\_busqueda.

| Medida | Resultado |
| :---- | :---- |
| Volumen de prueba | Pendiente de ejecución |
| Consulta | Búsqueda por prefijo de título, solo publicados |
| Plan antes del índice | Pendiente de ejecución |
| Plan después del índice (ix\_contents\_busqueda) | Pendiente de ejecución |
| totalKeysExamined y totalDocsExamined (antes / después) | Pendiente de ejecución |
| Mediana en ms (antes / después) | Pendiente de ejecución |
| ¿Cumple los 500 ms del RNF10? | Pendiente de ejecución |

**2.5 Ejemplos representativos**

Las fechas se guardan en UTC. Los campos comunes de contents son \_id (el contentId), type, title, titleSearch, synopsis, releaseYear, genres, productionCountries, audioLanguages, subtitleLanguages, ageRating, coverUrl, status, createdAt y updatedAt.

**Película (contents, type \= MOVIE)**

| {   "\_id": "5f0c3a9e-1b7d-4c1e-9a52-0d6f3b8a7e11",   "type": "MOVIE",   "title": "El Faro de los Andes",   "titleSearch": "el faro de los andes",   "synopsis": "Un farero aislado descubre una señal desde la cordillera.",   "releaseYear": 2019,   "genres": \["Drama", "Aventura"\],   "productionCountries": \["CO"\],   "audioLanguages": \["es"\],   "subtitleLanguages": \["en", "pt"\],   "ageRating": 12,   "coverUrl": "https\://img.cineconecta.example/covers/faro.jpg",   "status": "PUBLISHED",   "createdAt": "2026-11-01T10:00:00Z",   "updatedAt": "2026-11-02T09:30:00Z",   "publishedAt": "2026-11-02T09:30:00Z",   "durationMinutes": 112,   "directors": \["Marta Rojas"\],   "cast": \[     {       "actorName": "Luis Vargas",       "characterName": "El farero"     },     {       "actorName": "Sofía Mora"     }   \] } |
| :---- |

**Serie (contents, type \= SERIES, temporadas y episodios embebidos)**

| {   "\_id": "a2d14c7e-83b5-4f06-b3e1-6c9d20f7a418",   "type": "SERIES",   "title": "Crónicas del Laberinto",   "titleSearch": "cronicas del laberinto",   "synopsis": "Un grupo de amigos descubre un laberinto que cambia cada noche.",   "releaseYear": 2022,   "genres": \["Fantasía", "Aventura"\],   "productionCountries": \["CO", "MX"\],   "audioLanguages": \["es"\],   "subtitleLanguages": \["en"\],   "ageRating": 12,   "coverUrl": "https\://img.cineconecta.example/covers/laberinto.jpg",   "status": "PUBLISHED",   "createdAt": "2026-11-01T10:00:00Z",   "updatedAt": "2026-11-02T09:30:00Z",   "publishedAt": "2026-11-02T09:30:00Z",   "seasons": \[     {       "seasonNumber": 1,       "description": "El origen del laberinto.",       "episodes": \[         {           "episodeId": "7c9e5b12-4d38-4a6f-8e21-b05f93c1d7a4",           "episodeNumber": 1,           "title": "La puerta",           "synopsis": "Aparece una puerta que nadie había visto.",           "durationMinutes": 48         },         {           "episodeId": "1b44e0a9-6f27-4c53-a9d8-3e7c52b814f0",           "episodeNumber": 2,           "title": "El mapa",           "synopsis": "Un mapa viejo señala el centro.",           "durationMinutes": 51         }       \]     },     {       "seasonNumber": 2,       "description": "Las consecuencias.",       "episodes": \[         {           "episodeId": "d90a3f68-25c1-4b7e-8f4a-c61e08b2d935",           "episodeNumber": 1,           "title": "El regreso",           "synopsis": "El laberinto vuelve a abrirse.",           "durationMinutes": 46         }       \]     }   \] } |
| :---- |

**Documental (contents, type \= DOCUMENTARY); el campo premios es un atributo agregado después (RF-CAT08), sin migrar los demás documentos**

| {   "\_id": "e83b7a15-90cd-4e2f-b6a4-1f5d8c3e7092",   "type": "DOCUMENTARY",   "title": "Voces del Río",   "titleSearch": "voces del rio",   "synopsis": "Comunidades ribereñas cuentan cómo cambia el río.",   "releaseYear": 2021,   "genres": \["Medio ambiente", "Sociedad"\],   "productionCountries": \["CO"\],   "audioLanguages": \["es"\],   "subtitleLanguages": \["en"\],   "ageRating": 7,   "coverUrl": "https\://img.cineconecta.example/covers/voces.jpg",   "status": "PUBLISHED",   "createdAt": "2026-11-01T10:00:00Z",   "updatedAt": "2026-11-02T09:30:00Z",   "publishedAt": "2026-11-02T09:30:00Z",   "durationMinutes": 74,   "directors": \["Camila Ortiz"\],   "topics": \["Medio ambiente", "Sociedad"\],   "interviewees": \["Jorge Cruz", "Laura Gómez"\],   "participatingSources": \[     {       "name": "Universidad ICESI",       "kind": "INSTITUCION"     }   \],   "premios": \["Mejor documental ambiental 2022"\] } |
| :---- |

**Mi lista (my\_list)**

| {   "profileId": 12,   "contentId": "5f0c3a9e-1b7d-4c1e-9a52-0d6f3b8a7e11",   "addedAt": "2026-11-20T18:42:10Z" } |
| :---- |

**Sesión de visualización (viewing\_sessions); el salto del control de avance no suma a watchedSeconds**

| {   "sessionId": "c4f2b8d1-7a39-4e50-9b16-2d8e6f0a4c73",   "profileId": 12,   "accountId": 5,   "contentId": "a2d14c7e-83b5-4f06-b3e1-6c9d20f7a418",   "episodeId": "7c9e5b12-4d38-4a6f-8e21-b05f93c1d7a4",   "contentType": "SERIES",   "durationSeconds": 2880,   "planIdAtStart": 2,   "subscriptionIdAtStart": 31,   "startedAt": "2026-11-20T19:00:00Z",   "endedAt": "2026-11-20T19:27:00Z",   "watchedSeconds": 1520,   "lastPositionSeconds": 1620 } |
| :---- |

**Progreso actual (viewing\_progress)**

| {   "profileId": 12,   "contentId": "a2d14c7e-83b5-4f06-b3e1-6c9d20f7a418",   "episodeId": "7c9e5b12-4d38-4a6f-8e21-b05f93c1d7a4",   "contentType": "SERIES",   "lastPositionSeconds": 1620,   "durationSeconds": 2880,   "completed": false,   "lastActivityAt": "2026-11-20T19:27:00Z" } |
| :---- |

**Administrador (admins); ejemplo propuesto**

| {   "adminId": "b71e9c04-5d82-4a3f-8c17-e92a6d40f5b8",   "email": "admin@cineconecta.example",   "passwordHash": "\$2b\$12\$... (hash bcrypt con sal, 60 caracteres)",   "role": "ADMIN",   "createdAt": "2026-10-30T14:00:00Z" } |
| :---- |

---

### **3\. Catálogo de objetos de la base de datos relacional**

Base cineconecta en PostgreSQL 18, creada con sql/postgres/01\_esquema.sql. Se conserva el modelo del anexo: las mismas cinco tablas, columnas, claves y nombres de restricciones (RNF12). Los tipos de Oracle del anexo se traducen así: VARCHAR2(n) → VARCHAR(n) y NUMBER(12,2) → NUMERIC(12,2); INTEGER, TIMESTAMP y CHAR(1) se mantienen. Las fechas se guardan en UTC. El catálogo se comprobó contra el diccionario de la base con sql/postgres/06\_catalogo.sql: 24 columnas, 19 restricciones además de los NOT NULL, 15 índices, 0 vistas y 0 procedimientos.

**3.1 Tablas, columnas y restricciones**

**ACCOUNTS**

| Columna | Tipo | Nulo | Clave | Restricciones |
| :---- | :---- | :---- | :---- | :---- |
| accountId | INTEGER (identidad) | No | PK (pk\_accounts) |   |
| fullName | VARCHAR(150) | No |   |   |
| email | VARCHAR(254) | No |   | UNIQUE sin distinguir mayúsculas (ux\_accounts\_email\_ci sobre LOWER(email)) |
| passwordHash | VARCHAR(255) | No |   | Hash bcrypt con sal, nunca texto plano (RNF01) |
| createdAt | TIMESTAMP | No |   | DEFAULT hora actual en UTC |

 

**PROFILES**

| Columna | Tipo | Nulo | Clave | Restricciones |
| :---- | :---- | :---- | :---- | :---- |
| profileId | INTEGER (identidad) | No | PK (pk\_profiles) |   |
| accountId | INTEGER | No | FK → ACCOUNTS (fk\_profiles\_account) |   |
| name | VARCHAR(60) | No |   | UNIQUE por cuenta sin distinguir mayúsculas (ux\_profiles\_name\_ci sobre accountId, LOWER(name)) |
| maxAgeRating | INTEGER | No |   | CHECK IN (0, 7, 12, 16, 18\) (ck\_profiles\_maxage) |
| isActive | CHAR(1) | No |   | CHECK IN ('0', '1') (ck\_profiles\_isactive); DEFAULT '1' |

 

**PLANS**

| Columna | Tipo | Nulo | Clave | Restricciones |
| :---- | :---- | :---- | :---- | :---- |
| planId | INTEGER (identidad) | No | PK (pk\_plans) |   |
| name | VARCHAR(60) | No |   | UNIQUE (uq\_plans\_name) |
| price | NUMERIC(12,2) | No |   | CHECK price \> 0 (ck\_plans\_price) |
| maxProfiles | INTEGER | No |   | CHECK maxProfiles \>= 1 (ck\_plans\_maxprofiles) |

 

**SUBSCRIPTIONS**

| Columna | Tipo | Nulo | Clave | Restricciones |
| :---- | :---- | :---- | :---- | :---- |
| subscriptionId | INTEGER (identidad) | No | PK (pk\_subscriptions) |   |
| accountId | INTEGER | No | FK → ACCOUNTS (fk\_subs\_account) | Exclusión de periodos superpuestos por cuenta (ex\_subs\_no\_overlap) |
| planId | INTEGER | No | FK → PLANS (fk\_subs\_plan) |   |
| startsAt | TIMESTAMP | No |   | CHECK endsAt \> startsAt (ck\_subs\_period) |
| endsAt | TIMESTAMP | No |   | CHECK endsAt \> startsAt (ck\_subs\_period) |

 

**PAYMENTS**

| Columna | Tipo | Nulo | Clave | Restricciones |
| :---- | :---- | :---- | :---- | :---- |
| paymentId | INTEGER (identidad) | No | PK (pk\_payments) |   |
| subscriptionId | INTEGER | No | FK → SUBSCRIPTIONS (fk\_payments\_subscription) | UNIQUE (uq\_payments\_subscription): a lo sumo un pago por suscripción |
| paidAt | TIMESTAMP | No |   |   |
| amount | NUMERIC(12,2) | No |   | CHECK amount \> 0 (ck\_payments\_amount) |
| reference | VARCHAR(100) | No |   | UNIQUE (uq\_payments\_reference) |

 

**3.2 Índices**

| Nombre | Tabla | Columnas | Para qué consulta |
| :---- | :---- | :---- | :---- |
| pk\_accounts, pk\_profiles, pk\_plans, pk\_subscriptions, pk\_payments | (cada tabla) | llave primaria | Búsqueda por identificador; MongoDB guarda accountId, profileId y planId |
| ux\_accounts\_email\_ci (único) | ACCOUNTS | LOWER(email) | Login por correo y registro sin correos repetidos (RF-CUE01, RF-CUE04) |
| ux\_profiles\_name\_ci (único) | PROFILES | accountId, LOWER(name) | Rechazar nombres repetidos en la cuenta (RF-PER02); también sirve de índice para fk\_profiles\_account |
| ix\_profiles\_account\_active (parcial) | PROFILES | accountId WHERE isActive \= '1' | Contar los perfiles activos de una cuenta al crear un perfil o contratar un plan (RF-PER04, RF-SUS03, RNF15) |
| uq\_plans\_name (único) | PLANS | name | Planes sin nombre repetido |
| ix\_subs\_account\_start | SUBSCRIPTIONS | accountId, startsAt DESC | Suscripción vigente e historial de una cuenta (RF-SUS02, RF-SUS07, RF-CUE05); también sirve de índice para fk\_subs\_account |
| ix\_subs\_plan | SUBSCRIPTIONS | planId | Índice de la FK fk\_subs\_plan (PostgreSQL no lo crea solo) y agrupación por plan del informe de ingresos (RF-ADM03) |
| ex\_subs\_no\_overlap (GiST) | SUBSCRIPTIONS | accountId \=, tsrange(startsAt, endsAt, '\[)') && | Índice que sostiene la restricción de exclusión (RF-SUS08) |
| uq\_payments\_subscription (único) | PAYMENTS | subscriptionId | Un pago por suscripción; también sirve de índice para la FK |
| uq\_payments\_reference (único) | PAYMENTS | reference | Referencias de pago sin repetir |
| ix\_payments\_paidat | PAYMENTS | paidAt | Informe de ingresos por rango de fechas (RF-ADM03). Medido con 120 000 pagos: de 38 a 16 ms (mediana), de Seq Scan a Bitmap Index Scan (docs/comparacion-indices-postgres.md, RNF09) |

 

**3.3 Vistas y procedimientos**

No se agregaron vistas ni procedimientos almacenados. Las reglas que no caben en una restricción se resuelven en la aplicación dentro de una transacción (subscriptions/services.py):

·        **Contratación:** bloquea la fila de la cuenta con SELECT ... FOR UPDATE y rechaza si hay una suscripción vigente o futura, si los perfiles activos superan el máximo del plan o si el pago se rechaza. Inserta la suscripción y el pago en la misma transacción (RF-SUS05, RF-SUS10, RNF04, RNF05).

·        **Informe de ingresos:** es una sola consulta parametrizada por fechas. Una vista no evitaría pasar los parámetros ni cambiaría el plan de ejecución.

·        **Un solo lugar para la lógica:** permite mostrarla y probarla en la sustentación con python manage.py demo\_contratacion.

 

**3.4 Objetos agregados al modelo suministrado**

Ninguno cambia la estructura del anexo: no hay tablas, columnas ni claves nuevas. Son restricciones, índices y valores por defecto (RNF13).

| Objeto agregado | Definición | Justificación | Requerimiento |
| :---- | :---- | :---- | :---- |
| Extensión btree\_gist | CREATE EXTENSION btree\_gist | Permite combinar \= sobre INTEGER con && sobre rangos en un mismo índice GiST, que necesita la restricción de exclusión | RF-SUS08 |
| ex\_subs\_no\_overlap | EXCLUDE USING gist (accountId WITH \=, tsrange(startsAt, endsAt, '\[)') WITH &&) | Impide desde la base dos suscripciones con periodos superpuestos en una cuenta. El rango \[) coincide con la regla de vigencia, así una suscripción puede empezar justo cuando termina la anterior. Es la última defensa si dos contrataciones simultáneas se saltaran el bloqueo de la aplicación | RF-SUS07, RF-SUS08, RNF05 |
| ck\_subs\_period | CHECK (endsAt \> startsAt) | Un periodo no puede terminar antes de empezar | RF-SUS06 |
| ck\_profiles\_maxage | CHECK (maxAgeRating IN (0, 7, 12, 16, 18)) | Mismos valores que ageRating en la colección contents de MongoDB, para comparar la clasificación al buscar y reproducir | RF-PER01, RF-PER07, RF-BUS04 |
| ck\_profiles\_isactive | CHECK (isActive IN ('0', '1')) | Equivale a un booleano con el tipo CHAR(1) del anexo. Los perfiles se desactivan, no se borran, y así las referencias desde MongoDB no quedan huérfanas | RF-PER05, RF-PER06 |
| ck\_plans\_price | CHECK (price \> 0\) | Precio positivo en COP | RF-SUS01 |
| ck\_plans\_maxprofiles | CHECK (maxProfiles \>= 1\) | Todo plan admite al menos un perfil | RF-SUS01, RF-PER04 |
| ck\_payments\_amount | CHECK (amount \> 0\) | No se registran pagos de valor cero o negativo | RF-SUS04, RF-SUS05 |
| ix\_profiles\_account\_active | INDEX ON profiles (accountId) WHERE isActive \= '1' | Acelera el conteo de perfiles activos, que se hace dentro de la transacción con la cuenta bloqueada; solo indexa los activos | RF-PER04, RF-SUS03, RNF15 |
| ix\_subs\_account\_start | INDEX ON subscriptions (accountId, startsAt DESC) | Búsqueda de la suscripción vigente e historial ordenado; cubre también la FK fk\_subs\_account | RF-SUS02, RF-SUS07, RF-CUE05 |
| ix\_subs\_plan | INDEX ON subscriptions (planId) | PostgreSQL no indexa las FK automáticamente; sin él, validar la referencia recorre toda la tabla | RF-ADM03 |
| ix\_payments\_paidat | INDEX ON payments (paidAt) | Filtro por rango de fechas del informe de ingresos; medido antes y después | RF-ADM03, RNF09 |
| Generadores de identidad | GENERATED BY DEFAULT AS IDENTITY en las cinco PK | Generan los valores de las llaves; siguen siendo INTEGER, como en el anexo | RNF12 |
| Valores por defecto | createdAt DEFAULT now() AT TIME ZONE 'UTC', isActive DEFAULT '1' | La fecha de registro la pone la base y todo perfil nuevo queda activo | RF-CUE01, RF-PER01 |

 

---

### **4\. Reflexión sobre el uso de IA generativa**

**Resumen del equipo:** El equipo usó herramientas de IA generativa como apoyo en cada módulo del proyecto: Claude y Claude Code en el catálogo de MongoDB y en el esqueleto de la aplicación, con el login, los perfiles y la seguridad; Claude y Antigravity en las suscripciones, los pagos y la interfaz; y ChatGPT y Antigravity en la visualización y la integración entre PostgreSQL y MongoDB. Se usaron para resolver dudas técnicas (transacciones, bloqueos, restricciones de exclusión, índices, hashing de contraseñas, Docker), proponer estructuras de código y esquemas, generar datos y pruebas, y redactar documentación. Ninguna propuesta se aceptó sin comprobarla: se verificó con pruebas automáticas, con demostraciones de concurrencia y de fallos antes del commit, con mediciones de EXPLAIN y con la ejecución en Docker, y varias se descartaron o se simplificaron cuando eran más complejas de lo que el equipo necesitaba. Las decisiones de diseño y los cambios entregados son responsabilidad de cada integrante, que puede explicarlos en la sustentación. 

Cada integrante escribe su parte con esta guía:

* **Qué le pedí a la IA** y en qué momento del proyecto.  
* **Qué aproveché** y qué descarté.  
* **Qué revisé o corregí yo.** Ejemplo: un caso en que la IA propuso algo incorrecto o incompleto y cómo lo detecté.  
* **Qué aprendí** sobre el tema y sobre cómo trabajar con IA.  
* **Límites:** qué decisiones tomé yo y por qué.

| Integrante | Reflexión |
| ----- | ----- |
| \[Ivan\] | Durante el desarrollo del módulo de catálogo en MongoDB utilicé Claude y Claude Code como herramientas de apoyo para definir las entradas y salidas de los requerimientos, diseñar el esquema de la colección contents con su validación, escribir el servicio de administración y búsqueda, generar datos de prueba y redactar la documentación. Aproveché las propuestas de estructura, las pruebas automáticas y los borradores de la justificación y del modelo documental, que luego ajusté a los requerimientos del proyecto. Revisé el código y los documentos contra lo que realmente quedó implementado. Por ejemplo, el generador de datos de prueba repetía directores en una misma película y las pruebas lo detectaron antes de cargar; también, la plantilla de documentación hablaba de campos e índices con nombres distintos a los del código, y los corregí comparando con el repositorio. Aprendí a modelar un catálogo en MongoDB con documentos embebidos, validadores e índices, y comprendí que no se deben aceptar las respuestas de la IA sin comprobarlas, ni escribir cifras de rendimiento que no se hayan medido. Las decisiones de diseño del catálogo, como retirar contenidos sin borrarlos y los índices que se crean, las revisé y puedo explicarlas; la responsabilidad de mis cambios y de lo que entrego es mía.  |
| \[Jose David\] | Durante el desarrollo del módulo de suscripciones y la interfaz utilicé Claude y Antigravity como apoyo para resolver dudas sobre transacciones en PostgreSQL, restricciones de exclusión, índices, la configuración de Docker y el diseño de las pantallas. Aproveché las explicaciones y propuestas que se ajustaban a los requerimientos del proyecto. Revisé las soluciones, su funcionamiento y los resultados de las pruebas. Por ejemplo, comprobé con demo\_contratacion que dos contrataciones simultáneas dejaran una sola suscripción y que un fallo antes del commit no dejara registros parciales (RNF04 y RNF05). También medí con EXPLAIN el efecto de ix\_payments\_paidat en el informe de ingresos (RNF09) y corregí el cálculo de los días a hora de Colombia. Aprendí a garantizar la consistencia con transacciones y bloqueos, a justificar un índice con mediciones y a no aceptar automáticamente las respuestas de la IA, sino a verificarlas con pruebas. Las decisiones sobre los requerimientos, la validación de las funcionalidades y los cambios incluidos en mis commits estuvieron bajo mi responsabilidad, procurando no afectar el trabajo de mis compañeros. |
| \[Juli\] | Usé un asistente de programación con IA (Claude) en mi módulo: el esqueleto del proyecto, el login de clientes y administradores, el registro, los perfiles, el historial y los usuarios de base de datos con privilegios mínimos. También lo usé para mantener actualizado el README. Descarté bastante. La primera versión del esqueleto traía Docker, scripts de roles y configuraciones que el equipo no sabía usar, así que pedí rehacerlo como un proyecto Django estándar. También descarté una propuesta de otra IA con ocho apps y carpetas vacías, y dejé una app por integrante. Corregí detalles como el nombre del proyecto y noté cuando el README no reflejaba lo que se había hecho. Aprendí cómo bcrypt guarda la sal dentro del hash, cómo SELECT ... FOR UPDATE impide que dos creaciones simultáneas de perfiles pasen el límite del plan y qué permisos necesita realmente la aplicación en cada base. Sobre trabajar con IA, aprendí que tiende a complicar de más: hay que darle un alcance concreto y exigir que cada cambio venga con su prueba. Las decisiones fueron mías: la estructura por persona, mantener todo simple y no subir nada sin probarlo. El código lo reviso para poder explicarlo en la sustentación. |
| \[Samuel\] | Durante el desarrollo del módulo de visualización e integración utilicé ChatGPT y Antigravity como herramientas de apoyo para resolver dudas sobre la conexión entre PostgreSQL y MongoDB, la gestión de las sesiones de reproducción y el manejo de errores. Aproveché las explicaciones, sugerencias y propuestas de implementación que se ajustaban a los requerimientos del proyecto. Revisé las soluciones, su funcionamiento y los resultados de las pruebas. Por ejemplo, durante la ejecución con Docker identifiqué problemas de compatibilidad con MongoDB y de configuración de PostgreSQL, los cuales fueron corregidos y verificados. Aprendí a integrar dos bases de datos diferentes y comprendí la importancia de no aceptar automáticamente las respuestas de la IA, sino de comprobarlas mediante pruebas. Las decisiones sobre los requerimientos, la validación de las funcionalidades y los cambios incluidos en mis commits estuvieron bajo mi responsabilidad, procurando no afectar el trabajo de mis compañeros.  |
|  |  |

---

### **5\. Repositorio del proyecto**

https\://github.com/JOSED235/ProyectoSID2Backyardigans.git · Rama principal: Main · Instrucciones de ejecución: ver `README.md` del repositorio.

