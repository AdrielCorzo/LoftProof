"""Datos de la portada: cifras reales, ranking de parejas por zona, mejores pichones y de qué sale la puntuación.

Todo sale de la base de datos (nada inventado) y se guarda en caché unos minutos: la portada es la página más visitada
y no debe hacer consultas pesadas en cada visita.
- Cifras: solo se enseñan cuando hay suficientes palomas (STATS_MIN_PIGEONS); con pocas no aportan.
- Zonas: dentro de la región por defecto, los países con más parejas en el ranking actual; cada uno con su top
  y un enlace al ranking filtrado. Usa la lista principal (palomar completo) o, si está vacía, la abierta.
- Pichones: las palomas de la última temporada con resultados propios, ordenadas por su puntuación.
"""
from django.core.cache import cache
from django.db.models import Count, Exists, Max, OuterRef, Q
from django.utils.formats import number_format
from django.utils.translation import gettext_lazy as _

from pigeons import tiebreak
from pigeons.models import RANKING_FIELDS, RANKING_ORDER, Pigeon
from pigeons.scoring import get_params
from races.models import Race, Result

from . import ranking
from .search import country_name

STATS_MIN_PIGEONS = 1000
ZONES = 4
ZONE_SIZE = 5
YOUNG_SIZE = 5
CACHE_SECONDS = 300

# Parentescos que se enseñan en la gráfica de la portada (los demás siguen contando, con menos peso)
KINSHIP_LABELS = (
    ("child", _("Hijos de la pareja")),
    ("sibling", _("Hermanos")),
    ("parent", _("Padres")),
    ("self", _("El macho y la hembra")),
    ("half_child", _("Hijos con otra pareja")),
    ("grandchild", _("Nietos")),
    ("nephew", _("Sobrinos")),
    ("cousin", _("Primos")),
)


def stats():
    """Palomas, carreras y países con resultados. None si todavía hay pocas palomas."""
    key = "loftproof:home-stats"
    data = cache.get(key)
    if data is None:
        races = Race.objects.exclude(source_status=Race.SourceStatus.EXCLUDED).exclude(
            permission=Race.Permission.NOT_ALLOWED)
        data = {
            "pigeons": Pigeon.objects.count(),
            "races": races.count(),
            "countries": races.order_by().values("country").distinct().count(),
            "pairs": ranking.ranked(ranking.region_for(), 0, listing=ranking.OPEN).count(),
        }
        cache.set(key, data, CACHE_SECONDS * 2)
    return data if data["pigeons"] >= STATS_MIN_PIGEONS else None


def zones():
    """Top de parejas en los países con más parejas en el ranking actual. Lista vacía si hay menos de 2 países."""
    key = "loftproof:home-zones"
    data = cache.get(key)
    if data is None:
        region = ranking.region_for()
        base = ranking.ranked(region, 0)
        if not base.exists():
            base = ranking.ranked(region, 0, listing=ranking.OPEN)
        codes = list(base.order_by().exclude(sire__country="").values_list("sire__country", flat=True)
                     .annotate(n=Count("id")).order_by("-n", "sire__country")[:ZONES])
        data = []
        for code in codes:
            zone = base.filter(Q(sire__country=code) | Q(dam__country=code)).select_related("sire", "dam", "region")
            rows = list(zone[:ZONE_SIZE])
            if rows:
                data.append({"code": code, "name": country_name(code),
                             "rows": ranking._decorate(rows, 1, ranking.ALL, zone, ZONE_SIZE)})
        if len(data) < 2:
            data = []
        cache.set(key, data, CACHE_SECONDS)
    return data


def youngsters():
    """Mejores pichones de la última temporada con resultados propios: (año, palomas)."""
    key = "loftproof:home-young"
    data = cache.get(key)
    if data is None:
        own = Result.objects.filter(pigeon=OuterRef("pk"))
        with_results = Pigeon.objects.filter(Exists(own), ranking_hidden=False, year__isnull=False, scored=True)
        season = with_results.aggregate(y=Max("year"))["y"]
        rows = []
        if season:
            qs = with_results.filter(year=season).order_by(*RANKING_ORDER)
            rows = tiebreak.rank_rows(qs, qs[:YOUNG_SIZE], 0, YOUNG_SIZE, RANKING_FIELDS,
                                      tiebreak.pigeon_results)  # empates por resultados, sin puestos compartidos
        data = (season, rows)
        cache.set(key, data, CACHE_SECONDS)
    return data


def kinship_weights():
    """Peso de cada parentesco en la puntuación de una pareja (los del panel), en % del mayor."""
    weights = get_params().pair_weights
    top = max(weights.values()) or 1
    rows = []
    for code, label in KINSHIP_LABELS:
        weight = weights.get(code, 0)
        if weight > 0:
            rows.append({"label": label, "weight": number_format(int(weight) if float(weight).is_integer() else weight), "pct": round(100 * weight / top)})
    return rows
