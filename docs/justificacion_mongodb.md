# Justificación de MongoDB para el catálogo (RP17)

CineConecta guarda en MongoDB el catálogo (`contents`) y la actividad de visualización (`my_list`, `viewing_sessions`, `viewing_progress`, `admins`). Este documento justifica esa decisión para el catálogo; la actividad se justifica en `docs/modelo-de-datos.md`.

## Qué pide el catálogo

| Requisito | Fuente |
|---|---|
| Tres tipos con campos distintos: película (duración, dirección, reparto con personaje), serie (temporadas y episodios) y documental (temas, entrevistados, fuentes) | RF-CAT03, RF-CAT04, RF-CAT06 |
| Varios atributos multivaluados por contenido: géneros, países, idiomas de audio y subtítulos | RF-CAT02 |
| Agregar atributos nuevos sin migrar los documentos existentes | RF-CAT08, RNF11 |
| Abrir una serie y ver todas sus temporadas y episodios | RF-BUS05 |
| Búsqueda paginada con filtros, en menos de 500 ms con el volumen de prueba | RF-BUS01 a 03, RNF10 |

## Por qué MongoDB se ajusta

**Estructura variable por tipo.** Una sola colección `contents` con el campo `type` guarda los tres subtipos, y cada documento tiene solo los campos de su tipo. En un modelo relacional habría dos opciones malas: una tabla por subtipo con uniones en cada consulta, o una tabla con muchas columnas vacías. El validador `$jsonSchema` usa `oneOf` para exigir los campos obligatorios de cada tipo (RF-CAT07). Así la base sigue rechazando documentos incompletos aunque el esquema sea flexible.

**Anidamiento natural.** Una temporada o un episodio no existen fuera de su serie, se consultan siempre con ella y solo los cambia el administrador. Por eso van embebidos en el documento. Abrir una serie (RF-BUS05) es una sola lectura por `_id`, y guardar una serie con sus temporadas es una escritura atómica de un documento. En relacional serían tres tablas (serie, temporada y episodio) y dos uniones.

**Atributos multivaluados como arreglos.** Géneros, países, idiomas, dirección, reparto, temas y entrevistados son arreglos dentro del documento. Un índice multikey (`genres`, `audioLanguages`) permite filtrar por ellos sin tablas intermedias. En relacional serían siete tablas de relación más.

**Atributos nuevos sin migración.** El esquema solo exige los campos obligatorios y no prohíbe campos adicionales. Agregar `premios` a un documental modifica ese documento, y los demás siguen siendo válidos sin cambiar nada (0 documentos migrados, comprobado en `test_atributo_nuevo_sin_migrar_los_demas`). En relacional haría falta un `ALTER TABLE` o una tabla de atributos genérica, difícil de validar y de consultar.

**Volumen y lectura.** El catálogo se lee mucho más de lo que se escribe. Con el índice `ix_contents_busqueda` la búsqueda paginada recorre solo las claves del prefijo y sale ya ordenada. `catalog/benchmark.py` mide si cumple el RNF10 con 50 000 contenidos; los resultados van en `docs/resultados_mongodb.md`.

## Limitaciones y cómo se manejan

| Limitación | Cómo se maneja |
|---|---|
| Sin llaves foráneas: nada impide que `my_list` o una sesión apunten a un contenido inexistente | La aplicación verifica la referencia antes de escribir (RNF06). Los contenidos nunca se borran: se retiran con `status = RETIRED` (RF-CAT09) |
| El esquema no puede expresar unicidad dentro de un arreglo (temporada o episodio repetidos) ni reglas que dependen de la fecha (año máximo) | `catalog/validation.py` las valida antes de guardar (RF-CAT05) y responde 400 con `[{field, reason}]` |
| Un índice único no impide repetidos dentro del mismo documento | La validación rechaza un `episodeId` repetido dentro de la serie. El índice único parcial `ux_contents_episode_id` lo impide entre contenidos |
| Las transacciones entre MongoDB y PostgreSQL no existen | Ninguna operación del catálogo escribe en PostgreSQL. La búsqueda solo lee el perfil y la suscripción |
| El documento crece con los episodios (límite de 16 MB) | Una serie con 10 temporadas de 20 episodios ocupa decenas de KB, muy por debajo del límite |
| El índice de texto busca por palabras completas, no por prefijo | Se guarda `titleSearch` (sin tildes y en minúscula) y se busca con una expresión regular anclada (`^prefijo`), que sí usa un índice normal |
| Dos administradores editando a la vez podrían perder cambios | Las ediciones escriben con la condición `updatedAt` igual al valor leído; si no coincide, se responde 409 |

## Conclusión

El catálogo es heterogéneo, jerárquico y de lectura intensiva, y su estructura debe poder crecer. Esas son las condiciones en las que un modelo documental es más simple y rápido que uno relacional. Las garantías que MongoDB no da (referencias, unicidad dentro de arreglos, reglas por fecha) las asume la aplicación de forma explícita y probada.
