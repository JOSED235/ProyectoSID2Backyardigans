"""Evaluador mínimo de $jsonSchema para las pruebas sin MongoDB.

Cubre solo las palabras clave que usa catalog/schema.py: bsonType, enum, required, properties,
items, minItems, minLength, maxLength, minimum, pattern, oneOf y not. Como MongoDB, no rechaza
propiedades adicionales salvo que el esquema diga additionalProperties: false (no lo dice).
"""
import re
from datetime import datetime

_TIPOS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "int": lambda v: isinstance(v, int) and not isinstance(v, bool) and -2**31 <= v < 2**31,
    "long": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "date": lambda v: isinstance(v, datetime),
}


def es_valido(valor, esquema):
    tipo = esquema.get("bsonType")
    if tipo is not None:
        tipos = tipo if isinstance(tipo, list) else [tipo]
        if not any(_TIPOS[t](valor) for t in tipos):
            return False
    if "enum" in esquema and not any(valor == e and type(valor) is type(e) for e in esquema["enum"]):
        return False
    if isinstance(valor, dict):
        if any(campo not in valor for campo in esquema.get("required", [])):
            return False
        for campo, sub in esquema.get("properties", {}).items():
            if campo in valor and not es_valido(valor[campo], sub):
                return False
    if isinstance(valor, list):
        if len(valor) < esquema.get("minItems", 0):
            return False
        if "items" in esquema and not all(es_valido(v, esquema["items"]) for v in valor):
            return False
    if isinstance(valor, str):
        if len(valor) < esquema.get("minLength", 0):
            return False
        if "maxLength" in esquema and len(valor) > esquema["maxLength"]:
            return False
        if "pattern" in esquema and not re.search(esquema["pattern"], valor):
            return False
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        if "minimum" in esquema and valor < esquema["minimum"]:
            return False
    if "oneOf" in esquema and sum(es_valido(valor, s) for s in esquema["oneOf"]) != 1:
        return False
    if "not" in esquema and es_valido(valor, esquema["not"]):
        return False
    return True
