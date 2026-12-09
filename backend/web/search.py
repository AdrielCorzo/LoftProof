"""Buscador de palomas con filtros (mismos filtros que el prototipo), pensado para millones de filas.

Las búsquedas de texto usan los índices trigram de anilla, nombre y palomar.
"""
import re
from urllib.parse import urlencode

from django.db.models import Exists, OuterRef, Q
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from loft.models import LoftBird
from pigeons.lookup import alias_owner_ids
from pigeons.models import RANKING_ORDER, Pigeon
from pigeons.rings import ring_key
from races.models import Race, Result

from .forms import COUNTRIES

COUNTRY_NAMES = dict(COUNTRIES)
FIELDS = ("mias", "sit", "en", "palomar", "pais", "anio", "sexo", "estado", "min", "res", "orden")
SEARCH_IN = [("all", gettext_lazy("Todo")), ("ring", gettext_lazy("Anilla")), ("name", gettext_lazy("Nombre")),
             ("loft", gettext_lazy("Palomar"))]
MIN_SCORES = ["50", "60", "70", "80"]
SORTS = [("score", gettext_lazy("Puntuación")), ("ring", gettext_lazy("Anilla")),
         ("new", gettext_lazy("Más recientes")), ("name", gettext_lazy("Nombre"))]
ORDERING = {"score": RANKING_ORDER, "ring": ("ring",), "new": ("-year", "ring"), "name": ("name", "ring")}


def _ring_like(text):
    return re.sub(r"[\s_/]+", "-", text.strip().upper())


def country_name(code):
    return str(COUNTRY_NAMES.get(code, code))


def search(params, user=None):
    """Devuelve (queryset, filtros activos, orden). `params` es request.GET.

    Con mias=1 busca solo entre las palomas que son o fueron de la cuenta (y sit= filtra su situación)."""
    q = (params.get("q") or "").strip()[:80]
    where = params.get("en") if params.get("en") in dict(SEARCH_IN) else "all"
    qs = Pigeon.objects.select_related("owner")
    active = []
    if params.get("mias") == "1" and user is not None and user.is_authenticated:
        mine = LoftBird.objects.filter(user=user, pigeon=OuterRef("pk"))
        situation = params.get("sit")
        if situation in LoftBird.Status.values:
            mine = mine.filter(status=situation)
            active.append(("sit", str(LoftBird.Status(situation).label)))
        qs = qs.filter(Exists(mine))
        active.insert(0, ("mias", _("Solo mis palomas")))
    if q:
        # La anilla se encuentra escrita como apareció, como en la clave interna o de cualquier otra forma equivalente.
        ring_q = (Q(ring__icontains=_ring_like(q)) | Q(ring_raw__icontains=q) | Q(ring=ring_key(q))
                  | Q(pk__in=alias_owner_ids(q)))
        name_q, loft_q = Q(name__icontains=q), Q(owner_label__icontains=q)
        qs = qs.filter({"ring": ring_q, "name": name_q, "loft": loft_q}.get(where, ring_q | name_q | loft_q))

    loft = (params.get("palomar") or "").strip()[:80]
    if loft:
        qs = qs.filter(owner_label__icontains=loft)
        active.append(("palomar", _("Palomar: %(v)s") % {"v": loft}))
    country = (params.get("pais") or "").strip().upper()[:2]
    if country:
        qs = qs.filter(country=country)
        active.append(("pais", country_name(country)))
    year = params.get("anio") or ""
    if year.isdigit():
        qs = qs.filter(year=int(year))
        active.append(("anio", year))
    sex = params.get("sexo")
    if sex in ("M", "H"):
        qs = qs.filter(sex=sex)
        active.append(("sexo", str(Pigeon.Sex(sex).label) if sex else ""))
    status = params.get("estado")
    if status in Pigeon.LinkStatus.values:
        qs = qs.filter(link_status=status)
        active.append(("estado", str(Pigeon.LinkStatus(status).label)))
    minimum = params.get("min")
    if minimum in MIN_SCORES:
        qs = qs.filter(scored=True, score__gte=int(minimum))
        active.append(("min", _("Puntuación ≥ %(v)s") % {"v": minimum}))
    if params.get("res") == "1":
        counted = Result.objects.filter(pigeon=OuterRef("pk")).exclude(race__permission=Race.Permission.NOT_ALLOWED)
        qs = qs.filter(Exists(counted))
        active.append(("res", _("Con resultados")))
    if where != "all" and q:
        active.insert(0, ("en", _("Buscar en: %(v)s") % {"v": dict(SEARCH_IN)[where]}))
    sort = params.get("orden") if params.get("orden") in ORDERING else "score"
    return qs.order_by(*ORDERING[sort]), active, sort


def without(params, key):
    """Querystring sin un filtro (para el botón ✕ de cada filtro activo)."""
    items = [(k, v) for k, v in params.items() if k != key and k != "p" and v]
    return "?" + urlencode(items) if items else "?"


def filter_options():
    countries = (Pigeon.objects.exclude(country="").order_by("country").values_list("country", flat=True).distinct())
    years = (Pigeon.objects.exclude(year__isnull=True).order_by("-year").values_list("year", flat=True).distinct())
    return {
        "countries": [(c, country_name(c)) for c in countries[:300]],
        "years": list(years[:80]),
        "search_in": SEARCH_IN,
        "statuses": Pigeon.LinkStatus.choices,
        "min_scores": MIN_SCORES,
        "sorts": SORTS,
        "situations": LoftBird.Status.choices,
    }
