"""Ranking de parejas reproductoras (macho × hembra), pensado para millones de palomas.

- Por años: year = 0 es «todos los años»; cualquier otro, el año de los pichones.
- Orden: puntuación (4 decimales), después confianza y por último id: el puesto nunca empata.
- Solo entran parejas con un mínimo de hijos o nietos que compitieron (panel) y no ocultas.
- 10 en la portada y 100 por página, sin COUNT(*): se pide una fila de más para saber si sigue.
"""
from django.core.cache import cache
from django.db.models import Q

from pigeons.models import PairScore
from pigeons.scoring import get_params

ORDER = ("-score", "-confidence", "id")
PAGE_SIZE = 100
MAX_PAGES = 100


def ranked(year=0, params=None):
    params = params or get_params()
    return (PairScore.objects.filter(year=year, ranking_hidden=False, competitors__gte=params.pair_min_competitors)
            .order_by(*ORDER))


def available_years():
    key = "loftproof:ranking-years"
    years = cache.get(key)
    if years is None:
        years = list(PairScore.objects.exclude(year=0).order_by("-year").values_list("year", flat=True).distinct()[:60])
        cache.set(key, years, 600)
    return years


def filtered(get):
    active = {}
    year = get.get("anio") or ""
    year = int(year) if year.isdigit() and 1950 <= int(year) <= 2100 else 0
    if year:
        active["anio"] = year
    qs = ranked(year)
    country = (get.get("pais") or "").strip().upper()[:2]
    if len(country) == 2 and country.isalpha():
        qs = qs.filter(Q(sire__country=country) | Q(dam__country=country))
        active["pais"] = country
    return qs, active


def _decorate(rows, start):
    for i, row in enumerate(rows, start=start):
        row.position = i
    return rows


def page(qs, number):
    number = max(1, min(MAX_PAGES, number))
    offset = (number - 1) * PAGE_SIZE
    rows = list(qs.select_related("sire", "dam")[offset: offset + PAGE_SIZE + 1])
    has_next = len(rows) > PAGE_SIZE and number < MAX_PAGES
    return {"rows": _decorate(rows[:PAGE_SIZE], offset + 1), "number": number, "has_next": has_next,
            "has_previous": number > 1}


def top(n=None):
    """Las mejores parejas (todos los años) para la portada. Se guarda 5 minutos."""
    params = get_params()
    n = n or params.ranking_home_size
    key = f"loftproof:pairs-top:{n}"
    rows = cache.get(key)
    if rows is None:
        rows = _decorate(list(ranked(0, params).select_related("sire", "dam")[:n]), 1)
        cache.set(key, rows, 300)
    return rows


def position(pair_score):
    """Puesto de una pareja en su ranking (o None si no entra). Con caché de 1 hora."""
    params = get_params()
    if pair_score.ranking_hidden or pair_score.competitors < params.pair_min_competitors:
        return None
    key = f"loftproof:pair-pos:{pair_score.pk}:{pair_score.score:.4f}"
    pos = cache.get(key)
    if pos is None:
        ahead = ranked(pair_score.year, params).filter(
            Q(score__gt=pair_score.score)
            | Q(score=pair_score.score, confidence__gt=pair_score.confidence)
            | Q(score=pair_score.score, confidence=pair_score.confidence, id__lt=pair_score.id)
        ).count()
        pos = ahead + 1
        cache.set(key, pos, 3600)
    return pos
