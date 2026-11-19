# RNF08 — Manejo de fallos e interrupciones

## 1. Objetivo

Definir y documentar el comportamiento de CineConecta cuando ocurre una caída de PostgreSQL, una caída de MongoDB o una interrupción durante una reproducción.

El sistema debe responder con un error HTTP 503 cuando un motor de base de datos no esté disponible y evitar escrituras parciales. Las sesiones que queden abiertas sin actividad deben finalizarse conservando la última posición registrada.

## 2. Escenarios de fallo

### POSTGRES_CAIDO

Cuando PostgreSQL no está disponible:

- No se permite contratar o renovar suscripciones.
- No se pueden verificar los perfiles ni las suscripciones necesarias para autorizar una reproducción.
- Las operaciones afectadas deben responder con HTTP 503 y un mensaje de indisponibilidad temporal.
- No debe iniciarse una reproducción si no se pudo completar la verificación de autorización.

### MONGO_CAIDO

Cuando MongoDB no está disponible:

- No se pueden consultar los contenidos necesarios para iniciar una reproducción.
- No se crean nuevas sesiones de reproducción.
- Las operaciones afectadas deben responder con HTTP 503 y un mensaje de indisponibilidad temporal.
- No deben realizarse escrituras parciales.

### INTERRUPCION

Cuando una reproducción se interrumpe sin recibir el control `END`:

- La sesión puede permanecer temporalmente en estado `PLAYING` o `PAUSED`.
- Se considera inactiva después de 30 minutos sin controles registrados.
- Un proceso automático revisa las sesiones cada 5 minutos.
- Las sesiones inactivas pasan al estado `ENDED` y registran `endedAt`.
- Se conservan `lastPositionSeconds` y `watchedSeconds`.
- El cierre por inactividad no marca automáticamente el contenido como completado.
- El proceso no sobrescribe el progreso actual de una sesión más reciente.

## 3. Implementación

La configuración se encuentra en `cineconecta/settings.py`:

```python
VIEWING_INACTIVITY_MINUTES = int(os.environ.get('VIEWING_INACTIVITY_MINUTES', '30'))
```

La función `cerrar_sesiones_inactivas()` se encuentra en `viewing/services.py`.

El comando de Django está implementado en:

`viewing/management/commands/cerrar_sesiones_inactivas.py`

Para ejecutar una simulación sin modificar datos:

```bash
docker compose exec -T web python manage.py cerrar_sesiones_inactivas
```

Para aplicar los cierres:

```bash
docker compose exec -T web python manage.py cerrar_sesiones_inactivas --aplicar
```

La ejecución automática está configurada en `docker-compose.yml` mediante el servicio `viewing-cleanup`, que ejecuta el comando cada 300 segundos.

## 4. Pruebas realizadas

Se ejecutó `scripts/prueba_sesiones_inactivas.py` y se comprobaron cinco casos:

1. La simulación identifica sesiones inactivas sin modificarlas.
2. Las sesiones `PLAYING` y `PAUSED` inactivas se cierran conservando posición, tiempo y estado de completado.
3. Las sesiones recientes permanecen abiertas.
4. El progreso de una sesión más reciente no se sobrescribe.
5. Una segunda ejecución no vuelve a cerrar sesiones ya finalizadas.

**Resultado:** 5 de 5 comprobaciones aprobadas.

Comando utilizado:

```bash
docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_sesiones_inactivas.py"
```

También se verificó que el servicio `viewing-cleanup` estaba activo y ejecutaba el comando en modo real.

## 5. Limitaciones y consideraciones

- Los 30 minutos son una decisión de configuración del proyecto, no un valor especificado por el requerimiento.
- El cierre se realiza en la siguiente revisión periódica, por lo que puede ocurrir después de cumplirse exactamente el límite.
- El sistema conserva el último progreso registrado; no calcula como tiempo visualizado el período de inactividad.
- El cierre por inactividad no actualiza `viewing_progress`, para evitar reemplazar información de reproducciones posteriores.
- Las pruebas descritas verifican el cierre por inactividad. No constituyen por sí solas una prueba de caída real de PostgreSQL o MongoDB.
- Las operaciones que escriben varios documentos requieren mecanismos adicionales de recuperación o compensación para garantizar completamente la ausencia de escrituras parciales ante una interrupción entre escrituras.

## 6. Conclusión

CineConecta dispone de un mecanismo de cierre por inactividad para sesiones de reproducción interrumpidas, con un límite configurable y ejecución periódica mediante Docker Compose.

El manejo de indisponibilidad de bases de datos contempla respuestas HTTP 503. La garantía completa de ausencia de escrituras parciales y la validación de caídas reales deben verificarse por separado.
