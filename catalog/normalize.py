"""Normalización de las entradas del catálogo antes de validar y guardar.

`normalizar_texto` también genera `titleSearch`, la versión del título sin tildes y en
minúscula que usa la búsqueda por prefijo (RF-BUS01).
"""
import re
import unicodedata

_ESPACIOS = re.compile(r"\s+")


def normalizar_texto(texto):
    """Minúsculas, sin tildes ni diéresis y con espacios simples. "  El Páramo " -> "el paramo"."""
    if texto is None:
        return ""
    descompuesto = unicodedata.normalize("NFKD", str(texto))
    sin_marcas = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return _ESPACIOS.sub(" ", sin_marcas).strip().lower()


def limpiar_cadena(valor):
    """Quita espacios sobrantes de una cadena; deja igual cualquier otro tipo."""
    if isinstance(valor, str):
        return _ESPACIOS.sub(" ", valor).strip()
    return valor


def limpiar_lista(valores, transformar=limpiar_cadena):
    """Limpia cada elemento, descarta los vacíos y quita repetidos conservando el orden.

    Si no recibe una lista la devuelve igual, para que la validación informe el tipo.
    """
    if not isinstance(valores, list):
        return valores
    resultado = []
    for v in valores:
        v = transformar(v)
        if v in ("", None):
            continue
        if v not in resultado:
            resultado.append(v)
    return resultado


def codigo_pais(valor):
    """ISO 3166-1 alfa-2 en mayúscula: " co" -> "CO"."""
    return limpiar_cadena(valor).upper() if isinstance(valor, str) else valor


def codigo_idioma(valor):
    """ISO 639-1 en minúscula: "ES" -> "es"."""
    return limpiar_cadena(valor).lower() if isinstance(valor, str) else valor


def entero(valor):
    """Convierte "2024" en 2024. Deja el valor igual si no es un entero válido (lo rechaza la validación)."""
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    if isinstance(valor, str) and re.fullmatch(r"\s*-?\d+\s*", valor):
        return int(valor)
    return valor


def escapar_prefijo(texto):
    """Prefijo normalizado y escapado para una expresión regular anclada (^...)."""
    return "^" + re.escape(normalizar_texto(texto))
