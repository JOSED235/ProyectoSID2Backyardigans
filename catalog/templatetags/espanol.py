"""Nombres en español para los códigos que se guardan en inglés (tipos, estados, idiomas).

Uso en plantillas: {% load espanol %} y {{ c.type|es }}, {{ codigo|idioma }}.
"""
from django import template

from catalog.etiquetas import IDIOMAS, TEXTOS

register = template.Library()


@register.filter
def es(codigo):
    return TEXTOS.get(codigo, codigo)


@register.filter
def idioma(codigo):
    return IDIOMAS.get(codigo, str(codigo).upper())


@register.filter
def idiomas(codigos):
    return ", ".join(idioma(c) for c in codigos or [])
