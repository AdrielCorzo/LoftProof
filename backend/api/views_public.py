"""Lo que se ve sin cuenta: portada, regiones, rankings, fichas de pareja y de paloma (básica), preguntas,
políticas y comprobación de pedigríes. Mismos límites por hora que las páginas web."""
from django.conf import settings
from django.db.models import Count, Q
from django.http import Http404
from django.utils.html import strip_tags
from django.utils.translation import gettext as _

from credits import pedigree as pedigree_pdf
from credits.models import PedigreeDownload
from legal.models import PolicyVersion
from loft import deadlines
from pedigrees.models import Dispute
from pigeons import tiebreak
from pigeons.lookup import find_pigeon
from pigeons.models import RANKING_FIELDS, RANKING_ORDER, PairScore, Pigeon
from web import home as home_data
from web import ranking
from web.markdown import render_policy
from web.views import _page_limit_reached, _pairs_of

from . import serializers as s
from .http import ApiError, endpoint, ok, page_number, paginate, throttled

AGES = {"all": PairScore.Age.ALL, "young": PairScore.Age.YOUNG, "old": PairScore.Age.OLD}
METRICS = {"score": ranking.ALL, "score_returned": ranking.RETURNED}
LISTINGS = {"main": ranking.MAIN, "open": ranking.OPEN}


def _page_limit(request):
    if _page_limit_reached(request):
        raise ApiError(429, "rate_limited", _("Demasiadas consultas seguidas. Prueba dentro de un rato."))


def pigeon_by_ring(ring):
    """La paloma de esa anilla, escrita como sea (con espacios, guiones o una variante guardada)."""
    ring = (ring or "").strip()[:40]
    pigeon = Pigeon.objects.filter(ring=ring.upper()).first() or (find_pigeon(ring) if ring else None)
    if pigeon is None:
        raise ApiError(404, "pigeon_not_found", _("No tenemos información de esa paloma."))
    return pigeon


@endpoint(("GET",))
def home(request):
    region, top_rows, listing = ranking.top()
    season, young = home_data.youngsters()
    return ok({
        "stats": home_data.stats(),
        "region": s.region(region) if region else None,
        "top_pairs": [s.pair_score(row) for row in top_rows],
        "top_listing": "open" if listing == ranking.OPEN else "main",
        "zones": [{"country": z["code"], "name": str(z["name"]), "pairs": [s.pair_score(r) for r in z["rows"]]}
                  for z in home_data.zones()],
        "young_season": season,
        "young": [{"position": p.position, **s.pigeon_mini(p)} for p in young],
        "prices": {"welcome": settings.CREDITS_WELCOME, "lookup": settings.CREDITS_LOOKUP,
                   "pedigree": settings.CREDITS_PEDIGREE, "referral": settings.CREDITS_REFERRAL},
    })


@endpoint(("GET",))
def regions(request):
    return ok({"results": [{**s.region(r), "deadlines": s.region_dates(deadlines.dates_for(r))}
                           for r in ranking.regions()]})


@endpoint(("GET",))
def ranking_pairs(request):
    """Ranking de parejas reproductoras. Filtros: region, year (0 = actual), age (all|young|old),
    metric (score|score_returned), listing (main = palomar completo | open) y country."""
    if not request.user.is_authenticated:
        throttled(request, "ranking", settings.PIGEON_PAGES_PER_IP_PER_HOUR, crawlers_ok=True)
    get = request.GET
    region = ranking.region_for((get.get("region") or "").strip().lower()[:20])
    year = get.get("year") or ""
    year = int(year) if year.isdigit() and 1950 <= int(year) <= 2100 else 0
    order = METRICS.get(get.get("metric"), ranking.ALL)
    age = AGES.get(get.get("age"), PairScore.Age.ALL)
    listing = LISTINGS.get(get.get("listing"), ranking.MAIN)
    qs = ranking.ranked(region, year, order=order, age=age, listing=listing).select_related("sire", "dam", "region")
    country = (get.get("country") or "").strip().upper()[:2]
    if len(country) == 2 and country.isalpha():
        qs = qs.filter(Q(sire__country=country) | Q(dam__country=country))
    limit = get.get("limit") or ""
    size = min(ranking.PAGE_SIZE, int(limit)) if limit.isdigit() and int(limit) > 0 else ranking.PAGE_SIZE
    params = ranking.get_params()
    shown = []  # las filas de esta página, para numerarlas por resultados

    def serialize(row):
        shown.append(row)
        return s.pair_score(row)

    body = paginate(request, qs, serialize, size=size, extra={
        "region": s.region(region) if region else None,
        "years": ranking.available_years(region),
        "filters": {"year": year, "age": next(k for k, v in AGES.items() if v == age),
                    "metric": next(k for k, v in METRICS.items() if v == order),
                    "listing": next(k for k, v in LISTINGS.items() if v == listing), "country": country or None},
        "rules": {"min_children": params.pair_min_children, "complete_coverage": params.complete_coverage,
                  "seasons": params.pair_max_years + 1, "min_field": params.min_field},
    })
    offset = (page_number(request) - 1) * size
    shown = ranking._decorate(shown, offset + 1, order, qs, size)  # empates por resultados, sin puestos compartidos
    body["results"] = [{**s.pair_score(row), "position": row.position} for row in shown]
    return ok(body)


@endpoint(("GET",))
def ranking_young(request):
    season, young = home_data.youngsters()
    return ok({"season": season, "results": [{"position": p.position, **s.pigeon_mini(p)} for p in young]})


@endpoint(("GET",))
def pair_detail(request, sire, dam):
    from web.faq import pair_relation_labels

    _page_limit(request)
    sire_p, dam_p = pigeon_by_ring(sire), pigeon_by_ring(dam)
    rows = list(PairScore.objects.filter(sire=sire_p, dam=dam_p, region__active=True)
                .select_related("region", "sire", "dam").order_by("region__position", "year"))
    if not rows and not Pigeon.objects.filter(sire=sire_p, dam=dam_p).exists():
        raise Http404
    wanted = (request.GET.get("region") or "").strip().lower()
    codes = list(dict.fromkeys(r.region.code for r in rows))
    code = wanted if wanted in codes else (codes[0] if codes else None)
    rows = [r for r in rows if r.region.code == code]
    overall = next((r for r in rows if r.year == 0 and r.age == PairScore.Age.ALL), None)
    breakdown = []
    if overall:
        for key, label in pair_relation_labels().items():
            item = (overall.breakdown or {}).get(key)
            if item:
                breakdown.append({"relation": key, "label": str(label), **item})
    children_qs = Pigeon.objects.filter(sire=sire_p, dam=dam_p).annotate(n_results=Count("results")).order_by(
        *RANKING_ORDER)
    children = tiebreak.rank_rows(children_qs, children_qs[:200], 0, 200, RANKING_FIELDS, tiebreak.pigeon_results)
    mini = s.pigeon_mini if request.user.is_authenticated else s.pigeon_basic  # sin cuenta, sin puntuación
    return ok({
        "sire": mini(sire_p), "dam": mini(dam_p), "regions": codes, "region": code,
        "overall": s.pair_score(overall, ranking.position(overall)) if overall else None,
        "position_open": ranking.position(overall, listing=ranking.OPEN) if overall else None,
        "scores": [s.pair_score(r, ranking.position(r)) for r in rows],
        "breakdown": breakdown,
        "children": [{**mini(c), "results": c.n_results} for c in children],
    })


@endpoint(("GET",))
def pigeon_detail(request, ring):
    """Ficha básica. Padres, parientes, resultados y pedigrí: GET /pigeons/<ring>/full/ (desbloqueada)."""
    from credits import services as credits

    _page_limit(request)
    pigeon = pigeon_by_ring(ring)
    user = request.user
    prices = {"lookup": settings.CREDITS_LOOKUP,
              "pedigree": credits.pedigree_price(user, pigeon) if user.is_authenticated else settings.CREDITS_PEDIGREE}
    if not user.is_authenticated:
        # Sin cuenta: solo anilla, nombre, sexo, año y palomar. La puntuación y las parejas piden cuenta.
        return ok({**s.pigeon_basic(pigeon), "has_more_info": credits.has_more_info(pigeon), "unlocked": False,
                   "is_mine": False, "access_until": None, "prices": prices})
    unlocked = credits.can_see_full(user, pigeon)
    body = {
        **s.pigeon_public(pigeon, status=unlocked),
        "has_more_info": credits.has_more_info(pigeon),
        "unlocked": unlocked,
        "is_mine": pigeon.owner_id == user.pk,
        "access_until": s.iso(credits.access_until(user, pigeon)),
        "pairs": [s.pair_score(row, ranking.position(row)) for row in _pairs_of(pigeon)],
        "prices": prices,
    }
    if unlocked:  # el estado de verificación y las disputas solo se ven pagando (o si es suya)
        body["open_disputes"] = pigeon.disputes.filter(status=Dispute.Status.OPEN).count()
    return ok(body)


@endpoint(("GET",))
def faq(request):
    from pigeons.scoring import get_params
    from web.faq import items

    return ok({"results": [{"number": n, "question": str(q), "answer_html": str(a),
                            "answer_text": " ".join(strip_tags(str(a)).split())}
                           for n, (q, a) in enumerate(items(get_params()), start=1)]})


@endpoint(("GET",))
def policy(request, kind):
    if kind not in PolicyVersion.Kind.values:
        raise Http404
    current = PolicyVersion.objects.filter(kind=kind, published_at__isnull=False).order_by("-version").first()
    if current is None:
        raise Http404
    english = request.LANGUAGE_CODE == "en"
    body = current.body_en if english else current.body_es
    html, toc = render_policy(body, f"s-{kind}")
    return ok({
        "kind": kind, "version": current.version,
        "title": current.title_en if english else current.title_es,
        "change_note": current.change_note_en if english else current.change_note_es,
        "effective_date": current.effective_date.isoformat(),
        "body_markdown": body,
        "body_html": html,  # generado aquí con el texto escapado: no lleva HTML de usuarios
        "toc": [{"id": anchor, "title": str(title)} for anchor, title in toc],
    })


@endpoint(("GET",))
def verify(request, code):
    throttled(request, "verify_pedigree", settings.PEDIGREE_VERIFICATIONS_PER_IP_PER_HOUR)
    code = (code or "").strip().upper()[:16]
    download = PedigreeDownload.objects.filter(code=code).select_related("pigeon").first()
    if download is None:
        raise ApiError(404, "not_found", _("No existe ningún pedigrí con ese código."))
    tree = download.snapshot.get("tree") or []
    return ok({
        "code": code,
        "valid": pedigree_pdf.fingerprint(download.snapshot) == download.fingerprint,
        "issued_at": s.iso(download.created_at),
        "fingerprint": download.fingerprint,
        "pigeon": s.tree_node(tree[0]) if tree else None,
        "parents": [s.tree_node(n) for n in tree[1:3]],
        "grandparents": [s.tree_node(n) for n in tree[3:7]],
        "results": download.snapshot.get("n_results", 0),
        "relatives_with_results": download.snapshot.get("n_relatives_with_results", 0),
    })
