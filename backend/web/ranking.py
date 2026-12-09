"""Ranking de parejas reproductoras (macho × hembra) por región, pensado para millones de palomas.

- Región: cada ranking es de una región (por ahora solo Estados Unidos). Solo cuentan las palomas
  declaradas a tiempo en esa región (pigeons/pairs.py).
- Por años: year = 0 es el ranking actual (esta temporada y las 2 anteriores, −10 % por temporada);
  cualquier otro, el año de las carreras.
- Carreras: todas, solo como pichones o solo como adultas.
- Dos órdenes: «todos los hijos» (score, cuenta las perdidas) y «sin perdidas» (score_returned).
- Dos listas: la principal (palomar completo: el criador declaró casi todas sus anillas) y la abierta
  (todas las parejas con datos suficientes).
- Orden, solo por resultados: puntuación (4 decimales), confianza y pichones que compitieron. Las que
  empatan en todo comparten puesto; «id» solo fija en qué orden salen en pantalla y entre páginas.
- Solo entran parejas con un mínimo de pichones con resultados (panel, 2 por defecto) y no ocultas.
- 10 en la portada y 100 por página, sin COUNT(*): se pide una fila de más para saber si sigue.
"""
from django.core.cache import cache
from django.db.models import Q

from pigeons.models import PairScore, Region
from pigeons.scoring import get_params

ALL, RETURNED = "todos", "sin-perdidas"
ORDERS = {
    ALL: ("score", "confidence", "children_competed"),
    RETURNED: ("score_returned", "confidence_returned", "children_returned"),
}
AGES = {"": PairScore.Age.ALL, "pichones": PairScore.Age.YOUNG, "adultas": PairScore.Age.OLD}
AGE_PARAM = {value: key for key, value in AGES.items()}
MAIN, OPEN = "principal", "abierto"
PAGE_SIZE = 100
MAX_PAGES = 100


def regions():
    """Regiones disponibles (con caché de 5 minutos)."""
    key = "loftproof:ranking-regions"
    rows = cache.get(key)
    if rows is None:
        rows = list(Region.available())
        cache.set(key, rows, 300)
    return rows


def region_for(code=""):
    available = regions()
    return next((r for r in available if r.code == code), None) or (available[0] if available else None)


def ranked(region, year=0, params=None, order=ALL, age=PairScore.Age.ALL, listing=MAIN):
    params = params or get_params()
    score, confidence, children = ORDERS.get(order, ORDERS[ALL])
    if region is None:
        return PairScore.objects.none()
    qs = PairScore.objects.filter(region=region, year=year, age=age, ranking_hidden=False,
                                  **{f"{children}__gte": params.pair_min_children, f"{score}__isnull": False})
    if listing == MAIN:
        qs = qs.filter(complete=True)
    return qs.order_by(f"-{score}", f"-{confidence}", f"-{children}", "id")


def available_years(region):
    if region is None:
        return []
    key = f"loftproof:ranking-years:{region.pk}"
    years = cache.get(key)
    if years is None:
        years = list(PairScore.objects.filter(region=region).exclude(year=0).order_by("-year")
                     .values_list("year", flat=True).distinct()[:60])
        cache.set(key, years, 600)
    return years


def filtered(get):
    """Lee los filtros de la dirección. Devuelve (consulta, filtros activos, región)."""
    region = region_for((get.get("region") or "").strip().lower()[:20])
    active = {}
    if region is not None:
        active["region"] = region.code
    year = get.get("anio") or ""
    year = int(year) if year.isdigit() and 1950 <= int(year) <= 2100 else 0
    if year:
        active["anio"] = year
    order = RETURNED if get.get("orden") == RETURNED else ALL
    if order == RETURNED:
        active["orden"] = order
    age = AGES.get(get.get("edad") or "", PairScore.Age.ALL)
    if age != PairScore.Age.ALL:
        active["edad"] = AGE_PARAM[age]
    listing = OPEN if get.get("lista") == OPEN else MAIN
    if listing == OPEN:
        active["lista"] = OPEN
    qs = ranked(region, year, order=order, age=age, listing=listing)
    country = (get.get("pais") or "").strip().upper()[:2]
    if len(country) == 2 and country.isalpha():
        qs = qs.filter(Q(sire__country=country) | Q(dam__country=country))
        active["pais"] = country
    return qs, active, region


def _ahead(qs, values, order=ALL) -> int:
    """Cuántas filas de la consulta están estrictamente por delante (por resultados, nunca por id)."""
    score_f, conf_f, children_f = ORDERS.get(order, ORDERS[ALL])
    score, confidence, children = values
    return qs.filter(
        Q(**{f"{score_f}__gt": score})
        | Q(**{score_f: score, f"{conf_f}__gt": confidence})
        | Q(**{score_f: score, conf_f: confidence, f"{children_f}__gt": children})
    ).count()


def numbered(rows, start=1, order=ALL, qs=None):
    """Puesto de cada fila (ya ordenadas): las que empatan en todo comparten puesto (1, 2, 2, 4…).
    Si la página no empieza en el 1, el puesto de la primera se cuenta en la consulta."""
    fields = ORDERS.get(order, ORDERS[ALL])
    previous = position = None
    for index, row in enumerate(rows, start=start):
        key = tuple(getattr(row, f) for f in fields)
        if key != previous:
            if index == start and start > 1 and qs is not None:
                position = _ahead(qs, key, order) + 1  # puede empatar con la última de la página anterior
            else:
                position = index
            previous = key
        row.position = position
    return rows


def _decorate(rows, start, order=ALL, qs=None):
    numbered(rows, start, order, qs)
    for row in rows:
        row.shown_score = row.score_returned if order == RETURNED else row.score
        row.shown_children = row.children_returned if order == RETURNED else row.children_competed
    return rows


def page(qs, number, order=ALL):
    number = max(1, min(MAX_PAGES, number))
    offset = (number - 1) * PAGE_SIZE
    rows = list(qs.select_related("sire", "dam", "region")[offset: offset + PAGE_SIZE + 1])
    has_next = len(rows) > PAGE_SIZE and number < MAX_PAGES
    return {"rows": _decorate(rows[:PAGE_SIZE], offset + 1, order, qs), "number": number, "has_next": has_next,
            "has_previous": number > 1}


def top(n=None):
    """Las mejores parejas (ranking actual) de la región por defecto para la portada. Se guarda 5 minutos.

    Devuelve (región, filas, lista): la principal si tiene parejas; si no, la abierta."""
    params = get_params()
    n = n or params.ranking_home_size
    region = region_for()
    if region is None:
        return None, [], MAIN
    key = f"loftproof:pairs-top:{region.pk}:{n}"
    cached = cache.get(key)
    if cached is None:
        listing = MAIN
        rows = list(ranked(region, 0, params).select_related("sire", "dam", "region")[:n])
        if not rows:
            listing = OPEN
            rows = list(ranked(region, 0, params, listing=OPEN).select_related("sire", "dam", "region")[:n])
        cached = (_decorate(rows, 1), listing)
        cache.set(key, cached, 300)
    return region, cached[0], cached[1]


def position(pair_score, order=ALL, listing=MAIN):
    """Puesto de una pareja en su ranking (o None si no entra). Con caché de 1 hora."""
    params = get_params()
    score_f, conf_f, children_f = ORDERS.get(order, ORDERS[ALL])
    score, confidence = getattr(pair_score, score_f), getattr(pair_score, conf_f)
    if (pair_score.ranking_hidden or score is None or getattr(pair_score, children_f) < params.pair_min_children
            or (listing == MAIN and not pair_score.complete)):
        return None
    key = f"loftproof:pair-pos:{listing}:{order}:{pair_score.pk}:{score:.4f}"
    pos = cache.get(key)
    if pos is None:
        qs = ranked(pair_score.region, pair_score.year, params, order, pair_score.age, listing)
        pos = _ahead(qs, (score, confidence, getattr(pair_score, children_f)), order) + 1
        cache.set(key, pos, 3600)
    return pos
