# Guion de la sustentación

Cubre todo lo que pide la entrega para la sustentación, en un orden que no estropea los datos de la demostración siguiente. Todas las rutas se comprobaron el 2026-11-28 con la base recién cargada.

## Antes de entrar (10 minutos)

1. Docker Desktop abierto. Desde la carpeta del proyecto:

   ```bash
   docker compose down -v
   docker compose up -d --build
   docker compose ps -a     # semillas debe quedar "Exited (0)"
   ```

   No correr las pruebas de `scripts/` después de esto: algunas contratan planes y cambian los datos de la demostración. Si el profesor pide verlas, correrlas al final.

2. Abrir los dos clientes de base de datos (lo pide la entrega):
   - **PostgreSQL:** pgAdmin o DBeaver en `localhost`, puerto `PG_PORT` del `.env`, base `cineconecta`, usuario `PG_USER`. O en consola: `docker compose exec postgres psql -U <PG_USER> -d cineconecta`.
   - **MongoDB:** Compass con `mongodb://root:<MONGO_ROOT_PASSWORD>@localhost:27017/?authSource=admin`, base `cineconecta`. O `docker compose exec mongo mongosh -u root -p <MONGO_ROOT_PASSWORD> --authenticationDatabase admin cineconecta`.
3. Navegador en `http://localhost:<WEB_PORT>`. Una ventana normal (cliente) y una privada (administrador).

Cuentas: todas con la contraseña `clave12345`. Administrador: `admin@cineconecta.com`.

| Cuenta | Para qué se usa |
|---|---|
| `carla@prueba.com` | Flujo completo (sin suscripción ni perfiles) |
| `bruno@prueba.com` | Rechazo por suscripción vencida y fallo antes del commit |
| `ana@prueba.com` | Rechazo por clasificación e historial con tres suscripciones |
| `diego@prueba.com` | Rechazo por máximo de perfiles (Premium, 5 de 5) |
| Una cuenta nueva que se registra en vivo | Dos contrataciones simultáneas |

## 1. Requerimientos implementados (2 min)

Mostrar `docs/requerimientos-implementados.md`: los 53 RF y los 17 RNF con su estado, dónde están y la prueba que los respalda. Explicar la arquitectura: PostgreSQL para cuentas, perfiles, planes, suscripciones y pagos; MongoDB para catálogo, Mi lista, actividad y administradores. Las referencias van de MongoDB a PostgreSQL (`profileId`, `accountId`, `planIdAtStart`); la aplicación las verifica antes de escribir.

## 2. Flujo completo (carla, 5 min)

| Paso | En pantalla | Qué mostrar |
|---|---|---|
| Entrar | Entrar con `carla@prueba.com` | |
| Contratar | Planes, elegir Estándar, "Aprobar el pago" | Mensaje de pago aprobado. En SQL, consulta A: 1 suscripción con su pago |
| Crear perfil | Perfiles, nombre `Carla`, clasificación 16 | Aparece en la lista |
| Seleccionar | "Seleccionar" en el perfil | La cabecera muestra el perfil |
| Buscar | Cartelera, escribir `la` y filtrar por tipo Serie | Resultados paginados, solo publicados y permitidos para 16+ |
| Abrir una serie | "La ruta del café" | Temporadas y episodios (RF-BUS05) |
| Reproducir | "▶ Ver" en un episodio, luego Pausar, Saltar a un segundo y Reanudar | En Compass, `viewing_sessions`: `watchedSeconds` no suma el salto, `planIdAtStart` es el del plan Estándar |
| Continuar viendo | Salir del reproductor sin finalizar y abrir "Continuar viendo" | El episodio con su posición, ordenado por actividad reciente |
| Historial | Planes, "Ver el historial" | La suscripción vigente con su pago (RF-CUE05) |

## 3. Rechazos (4 min)

| Rechazo | Pasos | Resultado esperado |
|---|---|---|
| Suscripción vencida | Entrar con `bruno@prueba.com`, seleccionar el perfil Bruno. Abrir la Cartelera | 403: "La cuenta no tiene una suscripción vigente" |
| | Mi lista, agregar "El páramo infinito" y pulsar "▶ Reproducir" | 403 con motivo de suscripción vencida: lo verifica PostgreSQL antes de crear la sesión |
| Clasificación no permitida | Entrar con `ana@prueba.com`, seleccionar Ana (18+), abrir la Cartelera y luego "Sombras en la noche" (18+). Sin pulsar Reproducir, en otra pestaña editar el perfil Ana a clasificación 12. Volver y pulsar "▶ Reproducir" | 403 "La clasificación del contenido (18+) supera el límite permitido". Explicar: la clasificación se lee de PostgreSQL en cada reproducción, no del navegador. Volver a poner Ana en 18 |
| | Con el perfil Niños (7+) | "Sombras en la noche" no aparece en la búsqueda, y su dirección directa responde 404 |
| Máximo de perfiles | Entrar con `diego@prueba.com`, Perfiles, crear `Extra` | 409 "Su plan permite 5 perfiles activos y ya tiene 5" |

## 4. Informes (3 min, ventana privada)

1. Administración, entrar con `admin@cineconecta.com`.
2. **Ingresos:** desde `2026-08-01` hasta mañana. Tabla por plan con total y suscripciones, y "Exportar a CSV". La suscripción de carla aparece en Estándar.
3. **Consumo:** desde `2026-09-01` hasta hoy. Por plan vigente al iniciar cada sesión y tipo de contenido: ana y diego aparecen en planes distintos por las sesiones históricas, y la reproducción de carla en Estándar / SERIES. "Exportar a CSV".
4. En la ventana del cliente, abrir `/suscripcion/informes/ingresos/`: 403 (la autorización se verifica en el servidor).

## 5. Concurrencia y fallo (4 min)

1. Registrar en vivo una cuenta nueva, por ejemplo `prueba.concurrencia@prueba.com` (Crear cuenta). Cerrar sesión.
2. Dos contrataciones simultáneas:

   ```bash
   docker compose exec web python manage.py demo_contratacion concurrencia --email prueba.concurrencia@prueba.com
   ```

   Una solicitud crea la suscripción y espera 3 s antes del `COMMIT`; la otra espera el bloqueo `FOR UPDATE` de la cuenta y se rechaza. Queda "1 vigente, 1 pago".
3. Fallo antes del commit:

   ```bash
   docker compose exec web python manage.py demo_contratacion fallo --email bruno@prueba.com
   ```

   Inserta suscripción y pago, falla y no queda nada.
4. Comprobarlo en la base con las consultas B y C (deben dar 0) y la consulta A para las dos cuentas.

## 6. Si preguntan

| Tema | Dónde mostrarlo |
|---|---|
| Índices antes y después | `docs/comparacion-indices-postgres.md` (de 38 a 16 ms, de `Seq Scan` a `Bitmap Index Scan`) y `docs/resultados_mongodb.md` (de 66 a 4,7 ms, de `COLLSCAN` a `IXSCAN`). Para repetirlas en vivo: `03_volumen.sql` y `05_indices_antes_despues.sql`, y `docker compose run --rm semillas python -m catalog.seed --total 50000` y luego `... python -m catalog.benchmark` (tardan unos minutos) |
| Restricciones de la base | `docker compose exec postgres psql -U <PG_USER> -d cineconecta -f /sql/04_casos_invalidos.sql` (en Git Bash anteponer `MSYS_NO_PATHCONV=1`): 10 rechazos, cada uno con su restricción |
| Validadores de MongoDB | Compass, pestaña Validation de `contents`, `my_list`, `viewing_sessions`, `viewing_progress` y `admins`. O `docker compose run --rm semillas python -m catalog.setup_db --comprobar`: 4 documentos inválidos rechazados |
| Privilegios mínimos (RNF17) | En psql: `SET ROLE cineconecta_app; DELETE FROM payments;` responde `permission denied`. En Compass entrar con `cineconecta_app` e intentar borrar una colección: no autorizado |
| Caída de un motor (RNF08) | `docker compose stop mongo` y abrir Mi lista: 503 con mensaje controlado. `docker compose start mongo` |
| Datos duplicados entre bases (RNF07) | `docs/modelo-de-datos.md` §4 y `conciliar_progreso_perfil` |
| Contraseñas | En SQL `SELECT email, passwordHash FROM accounts LIMIT 3;`: solo hashes `$2b$12$...` |

## Consultas para mostrar en la base

```sql
-- A. Suscripciones y pagos de una cuenta
SELECT a.email, s.subscriptionId, pl.name, s.startsAt, s.endsAt, p.paymentId, p.amount, p.reference
FROM subscriptions s
JOIN accounts a ON a.accountId = s.accountId
JOIN plans pl ON pl.planId = s.planId
LEFT JOIN payments p ON p.subscriptionId = s.subscriptionId
WHERE a.email IN ('prueba.concurrencia@prueba.com', 'bruno@prueba.com', 'carla@prueba.com')
ORDER BY a.email, s.startsAt;

-- B. Períodos superpuestos en una misma cuenta (debe dar 0)
SELECT COUNT(*) FROM subscriptions s1
JOIN subscriptions s2 ON s1.accountId = s2.accountId AND s1.subscriptionId < s2.subscriptionId
 AND tsrange(s1.startsAt, s1.endsAt, '[)') && tsrange(s2.startsAt, s2.endsAt, '[)');

-- C. Suscripciones sin pago o pagos sin suscripción (debe dar 0)
SELECT COUNT(*) FROM subscriptions s LEFT JOIN payments p ON p.subscriptionId = s.subscriptionId
WHERE p.paymentId IS NULL;
```

```js
// MongoDB (mongosh o la barra de filtros de Compass)
db.viewing_sessions.find({ accountId: <accountId de carla> }).sort({ startedAt: -1 })
db.viewing_progress.find({ profileId: <profileId de Carla> })
db.viewing_sessions.find({ _id: /^historica-/ })          // sesiones históricas bajo planes distintos
db.contents.findOne({ _id: "c1000000-0000-0000-0000-000000000003" })   // serie con temporadas embebidas
db.my_list.find({ profileId: <profileId> })
```
