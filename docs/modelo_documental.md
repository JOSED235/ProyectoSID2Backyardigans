# Modelo documental del catálogo (RP15)

Complementa la sección 3 de `docs/modelo-de-datos.md`, con lo que se implementó para la colección `contents` en `catalog/`. Si hay diferencias, este documento describe lo implementado.

## Colección `contents`

Un documento por contenido. `_id` es el `contentId`, un UUID v4 que genera el servidor. Campos que agrega la aplicación además de los del modelo:

| Campo | Para qué |
|---|---|
| `titleSearch` | Título en minúscula y sin tildes. Búsqueda por prefijo (RF-BUS01) |
| `updatedAt` | Última modificación. Condición optimista de las ediciones (409 si cambió) |
| `publishedAt`, `retiredAt` | Momento de publicar y de retirar (RF-CAT01, RF-CAT09) |
| `retiredEpisodeIds` | episodeId de episodios quitados de la serie, que no se pueden volver a usar (RF-CAT09) |

Estados: `DRAFT` → `PUBLISHED` → `RETIRED`. Se crea en DRAFT, se publica solo desde DRAFT y se retira desde cualquiera de los otros dos. Retirar no borra el documento.

### Ejemplo: película

```json
{
  "_id": "c1000000-0000-0000-0000-000000000001",
  "type": "MOVIE",
  "title": "El páramo infinito",
  "titleSearch": "el paramo infinito",
  "synopsis": "Expedición a los frailejones del Sumapaz.",
  "releaseYear": 2024,
  "genres": ["Aventura", "Drama"],
  "productionCountries": ["CO"],
  "audioLanguages": ["es"],
  "subtitleLanguages": ["en"],
  "ageRating": 7,
  "coverUrl": "https://via.placeholder.com/300x450?text=El+Paramo",
  "status": "PUBLISHED",
  "createdAt": "2026-09-01T12:00:00Z",
  "updatedAt": "2026-09-01T12:00:00Z",
  "publishedAt": "2026-09-02T12:00:00Z",
  "durationMinutes": 95,
  "directors": ["Laura Gómez"],
  "cast": [{ "actorName": "Carlos Julio", "characterName": "Guía" }]
}
```

### Ejemplo: serie con dos temporadas

```json
{
  "_id": "c1000000-0000-0000-0000-000000000003",
  "type": "SERIES",
  "title": "La ruta del café",
  "titleSearch": "la ruta del cafe",
  "synopsis": "Tres generaciones de una familia caficultora.",
  "releaseYear": 2023,
  "genres": ["Drama"],
  "productionCountries": ["CO"],
  "audioLanguages": ["es"],
  "subtitleLanguages": ["es", "en"],
  "ageRating": 12,
  "coverUrl": "https://via.placeholder.com/300x450?text=Ruta+Cafe",
  "status": "PUBLISHED",
  "createdAt": "2026-09-01T12:00:00Z",
  "seasons": [
    { "seasonNumber": 1, "description": "La cosecha", "episodes": [
      { "episodeId": "e1000000-0000-0000-0000-000000000001", "episodeNumber": 1, "title": "Semilla",
        "synopsis": "La familia recibe una oferta por la finca.", "durationMinutes": 48 },
      { "episodeId": "e1000000-0000-0000-0000-000000000002", "episodeNumber": 2, "title": "Tostión",
        "synopsis": "Primeros problemas en la producción.", "durationMinutes": 52 } ] },
    { "seasonNumber": 2, "description": "La exportación", "episodes": [
      { "episodeId": "e1000000-0000-0000-0000-000000000003", "episodeNumber": 1, "title": "Puerto",
        "synopsis": "El primer contenedor sale de Buenaventura.", "durationMinutes": 50 } ] }
  ]
}
```

### Ejemplo: documental con un atributo nuevo (RF-CAT08)

```json
{
  "_id": "c1000000-0000-0000-0000-000000000006",
  "type": "DOCUMENTARY",
  "title": "Páramos que respiran",
  "titleSearch": "paramos que respiran",
  "synopsis": "Cómo los páramos andinos regulan el agua de las ciudades.",
  "releaseYear": 2025,
  "genres": ["Documental", "Naturaleza"],
  "productionCountries": ["CO"],
  "audioLanguages": ["es"],
  "subtitleLanguages": ["en"],
  "ageRating": 0,
  "coverUrl": "https://via.placeholder.com/300x450?text=Paramos",
  "status": "PUBLISHED",
  "createdAt": "2026-09-01T12:00:00Z",
  "durationMinutes": 75,
  "directors": ["Simón Hernández"],
  "topics": ["Páramos", "Agua"],
  "interviewees": ["Brigitte Baptiste"],
  "participatingSources": [{ "name": "Instituto Humboldt", "kind": "INSTITUCION" }],
  "premios": [{ "nombre": "Festival de Cine Verde", "anio": 2025 }]
}
```

`premios` no está en el esquema ni en ningún otro documento: el validador lo acepta porque no prohíbe campos adicionales.

## Validación en dos niveles

| Nivel | Dónde | Qué valida |
|---|---|---|
| Base | `catalog/schema.py` (`$jsonSchema`, `validationLevel: strict`) | Campos comunes obligatorios; tipos, enumeraciones (`type`, `status`, `ageRating`), longitudes y formatos (ISO, `https://`); con `oneOf`, los campos obligatorios de cada tipo; películas y documentales sin `seasons` |
| Aplicación | `catalog/validation.py` | Lo mismo, con errores `[{field, reason}]`, y además: año entre 1888 y el actual + 1; temporada repetida ("Temporada 2 repetida") y episodio repetido en una temporada (RF-CAT05); episodeId repetido dentro de la serie; nombres de atributo sin `$` ni punto; una serie se publica solo con al menos un episodio |

## Índices

Creados por `python -m catalog.setup_db` con nombre fijo.

| Índice | Claves | Consulta que atiende |
|---|---|---|
| `ix_contents_busqueda` | `{status: 1, titleSearch: 1, _id: 1, ageRating: 1}` | Búsqueda por prefijo (RF-BUS01, 03, 04). Sigue la regla igualdad, orden y rango: `status` por igualdad; `titleSearch` y `_id` dan el orden de la paginación sin ordenar en memoria, y el prefijo es un rango sobre `titleSearch`; `ageRating ≤ máximo` se filtra con las claves del índice antes de leer documentos |
| `ix_contents_navegacion` | `{status: 1, type: 1, releaseYear: -1}` | Navegación sin texto, filtrada por tipo y año (RF-BUS02) |
| `ix_contents_generos` | `{genres: 1}` | Filtro por género (arreglo, multikey) |
| `ix_contents_audio` | `{audioLanguages: 1}` | Filtro por idioma de audio (arreglo, multikey). Un índice compuesto no admite dos arreglos, por eso va separado del de géneros |
| `ux_contents_episode_id` | `{"seasons.episodes.episodeId": 1}` único, parcial sobre `$exists: true` | RF-CAT09: un episodeId no puede estar en dos contenidos. Es parcial porque películas y documentales no tienen episodios |
| `_id_` | `{_id: 1}` (de MongoDB) | contentId único: un id retirado no se puede reutilizar (409) |

Cambio respecto a `docs/modelo-de-datos.md`: allí se proponía un índice de texto sobre `title`. Ese índice busca palabras completas y RF-BUS01 necesita prefijos, así que se reemplazó por `titleSearch` con `ix_contents_busqueda`.

## Consultas que justifican el diseño

Búsqueda paginada desde un perfil (RF-BUS01 a 04). `maxAgeRating` se lee en el servidor desde PostgreSQL:

```js
db.contents.find({ status: "PUBLISHED", ageRating: { $lte: 16 },
                   titleSearch: { $regex: "^la ruta" },
                   type: "SERIES", genres: "Drama", audioLanguages: "es", releaseYear: 2023 },
                 { title: 1, type: 1, releaseYear: 1, coverUrl: 1, ageRating: 1 })
           .sort({ titleSearch: 1, _id: 1 }).skip(0).limit(20)
db.contents.countDocuments({ /* mismo filtro */ })   // totalItems y totalPages
```

Abrir una serie (RF-BUS05): una lectura; el orden de temporadas y episodios lo pone la aplicación:

```js
db.contents.findOne({ _id: "c1000000-0000-0000-0000-000000000003", status: "PUBLISHED", ageRating: { $lte: 12 } })
```

Retirar sin borrar (RF-CAT09), con condición optimista:

```js
db.contents.replaceOne({ _id: "<contentId>", updatedAt: ISODate("<valor leído>") },
                       { /* mismo documento */ status: "RETIRED", retiredAt: ISODate(), updatedAt: ISODate() })
```

Agregar un atributo a un solo documento (RF-CAT08): los demás no cambian.

```js
db.contents.replaceOne({ _id: "<contentId>", updatedAt: ISODate("<valor leído>") },
                       { /* documento */ premios: [{ nombre: "India Catalina", anio: 2025 }] })
```

Resúmenes para Mi lista o Continuar viendo (`get_summaries`), en una sola consulta:

```js
db.contents.find({ _id: { $in: ["<id1>", "<id2>"] } }, { title: 1, type: 1, releaseYear: 1, coverUrl: 1, ageRating: 1, status: 1 })
```

## Datos de prueba (RP10, RP11, RP14)

- `python -m catalog.seed --total 500`: 6 contenidos demo con id fijo y 494 generados. Los demo incluyen los tres tipos, dos series con varias temporadas, uno retirado y uno con un atributo nuevo.
- `python -m catalog.seed --total 50000`: volumen para `benchmark`. Proporciones: 50 % películas, 30 % series (de 1 a 4 temporadas con 4 a 10 episodios), 20 % documentales; 85 % publicados, 10 % borradores y 5 % retirados. La semilla es fija, así que repetir la carga no duplica.
- Casos positivos y negativos de cada regla: `catalog/tests/test_validation.py` y `test_administracion.py`. `setup_db --comprobar` intenta insertar 4 documentos inválidos para comprobar que el validador de la base los rechaza.
