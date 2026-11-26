# Resultados de MongoDB: índices del catálogo antes y después (RNF09, RNF10)

Generado con `python -m catalog.benchmark` el 2026-11-26 03:50 UTC.
Documentos en `contents`: **50000** (42473 publicados). Repeticiones por medición: 15 (se informa la mediana, tras una ejecución de calentamiento).
Servidor: MongoDB 8.3.17.

El tiempo medido es el de `Catalogo.buscar` completo: `count_documents` + página ordenada.

| Consulta utilizada | Resultado obtenido |
|---|---|
| **Búsqueda por prefijo de título** (antes de los índices)<br>`{'status': 'PUBLISHED', 'ageRating': {'$lte': 16}, 'titleSearch': {'$regex': '^la'}}`<br>sort `{'titleSearch': 1, '_id': 1}`, página 1 de 20 | Plan: `SORT → COLLSCAN`<br>Claves examinadas: 0 · documentos examinados: 50000 · devueltos: 20 · executionTimeMillis: 46<br>Total de resultados: 6939 · **mediana 66.1 ms** |
| **Prefijo + filtros combinados** (antes de los índices)<br>`{'status': 'PUBLISHED', 'ageRating': {'$lte': 16}, 'titleSearch': {'$regex': '^el'}, 'type': 'SERIES', 'genres': 'Drama', 'audioLanguages': 'es'}`<br>sort `{'titleSearch': 1, '_id': 1}`, página 1 de 20 | Plan: `SORT → COLLSCAN`<br>Claves examinadas: 0 · documentos examinados: 50000 · devueltos: 20 · executionTimeMillis: 27<br>Total de resultados: 78 · **mediana 39.6 ms** |
| **Navegación por tipo y año, página 3** (antes de los índices)<br>`{'status': 'PUBLISHED', 'ageRating': {'$lte': 18}, 'type': 'MOVIE', 'releaseYear': 2020}`<br>sort `{'titleSearch': 1, '_id': 1}`, página 3 de 20 | Plan: `SKIP → SORT → COLLSCAN`<br>Claves examinadas: 0 · documentos examinados: 50000 · devueltos: 20 · executionTimeMillis: 23<br>Total de resultados: 244 · **mediana 29.5 ms** |
| **Búsqueda por prefijo de título** (después de los índices)<br>`{'status': 'PUBLISHED', 'ageRating': {'$lte': 16}, 'titleSearch': {'$regex': '^la'}}`<br>sort `{'titleSearch': 1, '_id': 1}`, página 1 de 20 | Plan: `LIMIT → FETCH → IXSCAN(ix_contents_busqueda)`<br>Claves examinadas: 22 · documentos examinados: 20 · devueltos: 20 · executionTimeMillis: 1<br>Total de resultados: 6939 · **mediana 4.7 ms** |
| **Prefijo + filtros combinados** (después de los índices)<br>`{'status': 'PUBLISHED', 'ageRating': {'$lte': 16}, 'titleSearch': {'$regex': '^el'}, 'type': 'SERIES', 'genres': 'Drama', 'audioLanguages': 'es'}`<br>sort `{'titleSearch': 1, '_id': 1}`, página 1 de 20 | Plan: `LIMIT → FETCH → IXSCAN(ix_contents_busqueda)`<br>Claves examinadas: 835 · documentos examinados: 662 · devueltos: 20 · executionTimeMillis: 7<br>Total de resultados: 78 · **mediana 8.4 ms** |
| **Navegación por tipo y año, página 3** (después de los índices)<br>`{'status': 'PUBLISHED', 'ageRating': {'$lte': 18}, 'type': 'MOVIE', 'releaseYear': 2020}`<br>sort `{'titleSearch': 1, '_id': 1}`, página 3 de 20 | Plan: `SKIP → SORT → FETCH → IXSCAN(ix_contents_navegacion)`<br>Claves examinadas: 244 · documentos examinados: 244 · devueltos: 20 · executionTimeMillis: 1<br>Total de resultados: 244 · **mediana 1.5 ms** |

**RNF10:** con índices, la búsqueda paginada más lenta tardó 8.4 ms (mediana): cumple el límite de 500 ms con 50000 documentos.

Índices usados (ver `catalog/setup_db.py` y `docs/modelo_documental.md`):

- `ix_contents_busqueda`: `{'status': 1, 'titleSearch': 1, '_id': 1, 'ageRating': 1}`
- `ix_contents_navegacion`: `{'status': 1, 'type': 1, 'releaseYear': -1}`
- `ix_contents_generos`: `{'genres': 1}`
- `ix_contents_audio`: `{'audioLanguages': 1}`
- `ux_contents_episode_id`: `{'seasons.episodes.episodeId': 1}`
