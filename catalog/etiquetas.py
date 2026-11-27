"""Textos en español para mostrar códigos y campos del catálogo, que se guardan en inglés."""
import re

TEXTOS = {
    "MOVIE": "Película", "SERIES": "Serie", "DOCUMENTARY": "Documental",
    "DRAFT": "Borrador", "PUBLISHED": "Publicado", "RETIRED": "Retirado",
    "PLAYING": "Reproduciendo", "PAUSED": "En pausa", "ENDED": "Finalizada",
    "FUENTE": "Fuente", "INSTITUCION": "Institución",
}

# Idiomas que ofrece el formulario de administración (ISO 639-1).
IDIOMAS = {
    "es": "Español", "en": "Inglés", "pt": "Portugués", "fr": "Francés", "it": "Italiano",
    "de": "Alemán", "ja": "Japonés", "ko": "Coreano", "zh": "Chino", "ru": "Ruso",
    "ar": "Árabe", "hi": "Hindi",
}

CAMPOS = {
    "title": "Título", "synopsis": "Sinopsis", "releaseYear": "Año de estreno", "genres": "Géneros",
    "productionCountries": "Países de producción", "audioLanguages": "Idiomas de audio",
    "subtitleLanguages": "Subtítulos", "ageRating": "Clasificación", "coverUrl": "URL de la portada",
    "durationMinutes": "Duración", "directors": "Dirección", "cast": "Reparto", "actorName": "actor",
    "characterName": "personaje", "topics": "Temas", "interviewees": "Entrevistados",
    "participatingSources": "Fuentes", "name": "nombre", "kind": "tipo", "seasons": "Temporadas",
    "seasonNumber": "número", "description": "descripción", "episodes": "episodio",
    "episodeNumber": "número", "episodeId": "identificador", "type": "Tipo", "documento": "Formulario",
    "attributeName": "Nombre del atributo", "attributeValue": "Valor del atributo",
}

_INDICE = re.compile(r"\[(\d+)\]")


def campo_legible(ruta):
    """'seasons[0].episodes[1].title' -> 'Temporadas n.º 1 › episodio n.º 2 › Título'."""
    ruta = _INDICE.sub(lambda m: f" n.º {int(m.group(1)) + 1}", str(ruta))
    partes = []
    for parte in ruta.split("."):
        nombre, _, resto = parte.partition(" ")
        partes.append(" ".join(x for x in (CAMPOS.get(nombre, nombre), resto) if x))
    return " › ".join(partes)
