"""Filtros de plantilla de LoftProof."""
from django import template
from django.template.defaultfilters import floatformat
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def puntos(pigeon, empty="—"):
    """Puntuación de una paloma con 2 decimales, o «—» si no tiene datos suficientes («sin puntuación»).
    Acepta la paloma o un diccionario con «score» (None = sin puntuación)."""
    if pigeon is None or pigeon == "":
        return ""
    if isinstance(pigeon, dict):
        value = pigeon.get("score")
    else:
        value = pigeon.score if getattr(pigeon, "scored", True) else None
    if value is None:
        return _("sin puntuación") if empty == "texto" else empty
    return floatformat(value, 2)
