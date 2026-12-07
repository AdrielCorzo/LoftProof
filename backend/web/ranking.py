"""Ranking de parejas reproductoras (macho × hembra), pensado para millones de palomas.

- Por años: year = 0 es el ranking actual (esta temporada y las 2 anteriores, −10 % por temporada);
  cualquier otro, el año de las carreras.
- Dos órdenes: «todos los hijos» (score, cuenta las perdidas) y «sin perdidas» (score_returned).
- Orden: puntuación (4 decimales), después confianza y por último id: el puesto nunca empata.
- Solo entran parejas con un mínimo de pichones con resultados (panel, 2 por defecto) y no ocultas.
- 10 en la portada y 100 por página, sin COUNT(*): se pide una fila de más para saber si sigue.
"""
from django.core.cache import cache
from django.db.models import Q

from pigeons.models import PairScore
from pigeons.scoring import get_params

ALL, RETURNED = "todos", "sin-perdidas"
ORDERS = {
    ALL: ("score", "confidence", "children_competed"),
    RETURNED: ("score_returned", "confidence_returned", "children_returned"),
}
ORDER = ("-score", "-confidence", "id")
PAGE_SIZE = 100
MAX_PAGES = 100


def ranked(year=0, params=None, order=ALL):
    params = params or get_params()
    score, confidence, children = ORDERS.get(order, ORDERS[ALL])
    return (PairScore.objects.filter(year=year, ranking_hidden=False, **{f"{children}__gte": params.pair_min_children},
                                     **{f"{score}__isnull": False})
            .order_by(f"-{score}", f"-{confidence}", "id"))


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
    order = RETURNED if get.get("orden") == RETURNED else ALL
    if order == RETURNED:
        active["orden"] = order
    qs = ranked(year, order=order)
    country = (get.get("pais") or "").strip().upper()[:2]
    if len(country) == 2 and country.isalpha():
        qs = qs.filter(Q(sire__country=country) | Q(dam__country=country))
        active["pais"] = country
    return qs, active


def _decorate(rows, start, order=ALL):
    for i, row in enumerate(rows, start=start):
        row.position = i
        row.shown_score = row.score_returned if order == RETURNED else row.score
        row.shown_children = row.children_returned if order == RETURNED else row.children_competed
    return rows


def page(qs, number, order=ALL):
    number = max(1, min(MAX_PAGES, number))
    offset = (number - 1) * PAGE_SIZE
    rows = list(qs.select_related("sire", "dam")[offset: offset + PAGE_SIZE + 1])
    has_next = len(rows) > PAGE_SIZE and number < MAX_PAGES
    return {"rows": _decorate(rows[:PAGE_SIZE], offset + 1, order), "number": number, "has_next": has_next,
            "has_previous": number > 1}


def top(n=None):
    """Las mejores parejas (ranking actual) para la portada. Se guarda 5 minutos."""
    params = get_params()
    n = n or params.ranking_home_size
    key = f"loftproof:pairs-top:{n}"
    rows = cache.get(key)
    if rows is None:
        rows = _decorate(list(ranked(0, params).select_related("sire", "dam")[:n]), 1)
        cache.set(key, rows, 300)
    return rows


def position(pair_score, order=ALL):
    """Puesto de una pareja en su ranking (o None si no entra). Con caché de 1 hora."""
    params = get_params()
    score_f, conf_f, children_f = ORDERS.get(order, ORDERS[ALL])
    score, confidence = getattr(pair_score, score_f), getattr(pair_score, conf_f)
    if pair_score.ranking_hidden or score is None or getattr(pair_score, children_f) < params.pair_min_children:
        return None
    key = f"loftproof:pair-pos:{order}:{pair_score.pk}:{score:.4f}"
    pos = cache.get(key)
    if pos is None:
        ahead = ranked(pair_score.year, params, order).filter(
            Q(**{f"{score_f}__gt": score})
            | Q(**{score_f: score, f"{conf_f}__gt": confidence})
            | Q(**{score_f: score, conf_f: confidence, "id__lt": pair_score.id})
        ).count()
        pos = ahead + 1
        cache.set(key, pos, 3600)
    return pos
