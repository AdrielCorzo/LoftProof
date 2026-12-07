"""Ranking de palomas por puntuación familiar, pensado para millones de filas.

- Orden: puntuación (4 decimales), después confianza y por último anilla: el puesto nunca empata.
- Solo entran palomas con datos suficientes (confianza mínima del panel) y que no estén ocultas.
- Sin COUNT(*) de la tabla: se pide una fila de más para saber si hay página siguiente.
"""
from django.core.cache import cache
from django.db.models import Q

from pigeons.models import Pigeon
from pigeons.scoring import get_params

ORDER = ("-score", "-score_confidence", "ring")
PAGE_SIZE = 50
MAX_PAGES = 200  # 10.000 palomas: más allá, mejor filtrar por país o año


def ranked(params=None):
    params = params or get_params()
    return (Pigeon.objects.filter(ranking_hidden=False, score_confidence__gte=params.ranking_min_confidence)
            .order_by(*ORDER))


def filtered(get):
    qs = ranked()
    active = {}
    country = (get.get("pais") or "").strip().upper()[:2]
    if len(country) == 2 and country.isalpha():
        qs = qs.filter(country=country)
        active["pais"] = country
    year = get.get("anio") or ""
    if year.isdigit() and 1950 <= int(year) <= 2100:
        qs = qs.filter(year=int(year))
        active["anio"] = year
    if get.get("sexo") in ("M", "H"):
        qs = qs.filter(sex=get["sexo"])
        active["sexo"] = get["sexo"]
    return qs, active


def page(qs, number):
    number = max(1, min(MAX_PAGES, number))
    offset = (number - 1) * PAGE_SIZE
    rows = list(qs.select_related("owner")[offset: offset + PAGE_SIZE + 1])
    has_next = len(rows) > PAGE_SIZE and number < MAX_PAGES
    rows = rows[:PAGE_SIZE]
    for i, pigeon in enumerate(rows, start=offset + 1):
        pigeon.position = i
    return {"rows": rows, "number": number, "has_next": has_next, "has_previous": number > 1}


def top(n=None):
    """Las mejores para la portada. Se guarda 5 minutos para no consultar en cada visita."""
    params = get_params()
    n = n or params.ranking_home_size
    key = f"loftproof:ranking-top:{n}"
    rows = cache.get(key)
    if rows is None:
        rows = list(ranked(params).values("ring", "name", "owner_label", "country", "year", "score",
                                          "score_delta", "score_updated_at")[:n])
        for i, row in enumerate(rows, start=1):
            row["position"] = i
        cache.set(key, rows, 300)
    return rows


def position(pigeon):
    """Puesto de una paloma en el ranking general (o None si no entra). Con caché de 1 hora."""
    params = get_params()
    if pigeon.ranking_hidden or pigeon.score_confidence < params.ranking_min_confidence:
        return None
    key = f"loftproof:ranking-pos:{pigeon.pk}:{pigeon.score:.4f}"
    pos = cache.get(key)
    if pos is None:
        ahead = ranked(params).filter(
            Q(score__gt=pigeon.score)
            | Q(score=pigeon.score, score_confidence__gt=pigeon.score_confidence)
            | Q(score=pigeon.score, score_confidence=pigeon.score_confidence, ring__lt=pigeon.ring)
        ).count()
        pos = ahead + 1
        cache.set(key, pos, 3600)
    return pos
