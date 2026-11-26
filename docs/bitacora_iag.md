# Bitácora de uso de IA generativa: catálogo en MongoDB (Ivan)

Parte de Ivan para la reflexión sobre el uso de IA (RP21). Juli la compila con las demás.

## Herramienta y uso

- **Herramienta:** Claude Code (asistente de programación en el editor), noviembre de 2026.
- **Para qué se usó:** escribir el módulo `catalog/`: esquema, validación, servicios, vistas, carga de datos, medición, pruebas y estos documentos. Se le dieron como insumo la especificación de requerimientos, `docs/modelo-de-datos.md` y el código de los compañeros.
- **Qué hice yo:** definí el alcance (mis requerimientos y lo que no debía tocar de los demás), revisé que el código cumpliera la especificación y decidí los supuestos que quedaron en el README.

## Decisiones en las que la IA ayudó y cómo se verificaron

| Decisión | Verificación |
|---|---|
| Búsqueda por prefijo con `titleSearch` en lugar del índice de texto del modelo | Pruebas `test_prefijo_sin_tildes_ni_mayusculas` y `test_caracteres_especiales_no_rompen_la_consulta`. El plan de ejecución queda pendiente de `benchmark` con MongoDB real |
| Validación en dos niveles (`$jsonSchema` y aplicación) | Un evaluador del esquema en las pruebas comprueba casos válidos e inválidos sin MongoDB. `setup_db --comprobar` lo confirma contra la base |
| Conservar los ids de la semilla de Samuel | Prueba `test_demo_con_ids_fijos_y_compatibles_con_visualizacion` |
| Condición optimista en las ediciones | Prueba `test_conflicto_de_concurrencia` |

## Errores de la IA que se corrigieron

- Escribió mensajes y documentación en inglés, aunque el proyecto exige español. Se tradujeron.
- Exigía UUID v4 en los ids, lo que habría rechazado los ids fijos de la semilla de visualización (`c1000000-...`). Se cambió a "formato UUID" para los ids guardados; los ids nuevos siguen siendo v4.
- `mongomock` no soporta el `bulk_write` de pymongo 4.20, así que la carga se cambió a `insert_many` por lotes.

## Límites

- Las pruebas usan `mongomock`, que no aplica el validador `$jsonSchema` ni los índices únicos parciales como lo hace MongoDB. Eso solo se verifica con `setup_db --comprobar` y `seed` contra una base real.
- No hay cifras de rendimiento hasta ejecutar `benchmark` con MongoDB: la IA no debe inventarlas, y no se escribió ninguna.
- La implementación de referencia que se mencionó en la tarea no estaba en el equipo. El módulo se escribió a partir de la especificación.
