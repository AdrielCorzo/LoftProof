"""Todo lo que LoftProof sabe de una paloma, para mostrarlo debajo del buscador.

- Puntuación familiar y de qué sale.
- Parientes con su puntuación, separados en vínculos verificados y sin verificar
  (mismo criterio que la puntuación: un pariente solo cuenta entero si el camino está verificado).
- Resultados de la paloma, solo de fuentes permitidas.
- Para el criador: si la paloma es o fue suya, su situación y sus notas privadas.
"""
from __future__ import annotations

from types import SimpleNamespace

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count, Q
from django.utils.translation import gettext_lazy as _

from pigeons.models import Pigeon
from pigeons.scoring import family, get_params
from races.models import Race

from .models import LoftBird, PigeonNote

ORDER = ["parent", "child", "sibling", "half_sibling", "grandparent", "grandchild", "uncle", "nephew", "cousin"]
GROUP_LABELS = {
    "parent": _("Padres"), "child": _("Hijos"), "sibling": _("Hermanos"), "half_sibling": _("Medios hermanos"),
    "grandparent": _("Abuelos"), "grandchild": _("Nietos"), "uncle": _("Tíos"), "nephew": _("Sobrinos"), "cousin": _("Primos"),
}
LABELS = {
    "parent": (_("Padre"), _("Madre"), _("Progenitor")),
    "child": (_("Hijo"), _("Hija"), _("Hijo/a")),
    "sibling": (_("Hermano"), _("Hermana"), _("Hermano/a")),
    "half_sibling": (_("Medio hermano"), _("Media hermana"), _("Medio hermano/a")),
    "grandparent": (_("Abuelo"), _("Abuela"), _("Abuelo/a")),
    "grandchild": (_("Nieto"), _("Nieta"), _("Nieto/a")),
    "uncle": (_("Tío"), _("Tía"), _("Tío/a")),
    "nephew": (_("Sobrino"), _("Sobrina"), _("Sobrino/a")),
    "cousin": (_("Primo"), _("Prima"), _("Primo/a")),
}
PER_GROUP = 30


def relation_label(relation, sex):
    male, female, other = LABELS[relation]
    return male if sex == "M" else female if sex == "H" else other


def link_factor(relation, own_status, other_status):
    """Mismo criterio que pigeons.scoring.compute_score."""
    verify = get_params().verify
    own = verify.get(own_status, 0.0)
    other = verify.get(other_status, 0.0)
    if relation in ("child", "grandchild"):
        return other
    if relation in ("parent", "grandparent"):
        return own
    return min(own, other)


def allowed_results(qs):
    return (qs.exclude(race__permission=Race.Permission.NOT_ALLOWED)
              .exclude(race__source_status=Race.SourceStatus.EXCLUDED))


RELATIVES_CACHE_SECONDS = 900


def relatives(pigeon: Pigeon) -> dict:
    """Parientes agrupados en verificados y sin verificar. Con caché: una paloma con miles de hijos
    no se recalcula en cada visita; la caché cambia sola cuando se recalcula su puntuación."""
    stamp = pigeon.score_updated_at.timestamp() if pigeon.score_updated_at else 0
    key = f"loftproof:relatives:{pigeon.pk}:{stamp}:{pigeon.link_status}"
    data = cache.get(key)
    if data is None:
        data = _relatives(pigeon)
        cache.set(key, data, RELATIVES_CACHE_SECONDS)
    return data


def _relatives(pigeon: Pigeon) -> dict:
    relations = family(pigeon)
    allowed = Q(results__isnull=False) & ~Q(results__race__permission=Race.Permission.NOT_ALLOWED) & \
        ~Q(results__race__source_status=Race.SourceStatus.EXCLUDED)
    relatives = (Pigeon.objects.filter(pk__in=list(relations))
                 .annotate(n_results=Count("results", filter=allowed))
                 .only("id", "ring", "name", "sex", "year", "score", "link_status", "owner_label"))
    verified, unverified = {}, {}
    for rel in relatives:
        relation = relations[rel.pk]
        factor = link_factor(relation, pigeon.link_status, rel.link_status)
        row = {"p": rel, "label": relation_label(relation, rel.sex), "factor": factor}
        (verified if factor >= 1.0 else unverified).setdefault(relation, []).append(row)

    def groups(source):
        out = []
        for relation in ORDER:
            rows = sorted(source.get(relation, []), key=lambda r: (-r["p"].score, r["p"].ring))
            if rows:
                out.append({"key": relation, "label": GROUP_LABELS[relation], "count": len(rows),
                            "rows": rows[:PER_GROUP], "more": max(0, len(rows) - PER_GROUP)})
        return out

    return {
        "verified": groups(verified),
        "unverified": groups(unverified),
        "n_verified": sum(len(v) for v in verified.values()),
        "n_unverified": sum(len(v) for v in unverified.values()),
    }


EMPTY_RELATIVES = {"verified": [], "unverified": [], "n_verified": 0, "n_unverified": 0}


def build(pigeon: Pigeon, user=None) -> dict:
    """Con `full` en falso (no la ha desbloqueado), solo lo básico: anilla, nombre, dueño, vínculo y puntuación.
    Árbol, parientes y resultados se ven al pagar 1 crédito (o gratis: dueño, su palomar o el administrador)."""
    from credits import services as credits

    authenticated = bool(user and user.is_authenticated)
    free = credits.is_free_for(user, pigeon)
    until = credits.access_until(user, pigeon) if authenticated and not free else None
    full = free or until is not None
    results = (list(allowed_results(pigeon.results.select_related("race")).order_by("-race__date")[:50])
               if full else [])
    data = {
        "pigeon": pigeon,
        # El desglose se guarda al calcular la puntuación: abrir una ficha no recalcula nada.
        "score": SimpleNamespace(results_used=pigeon.score_results, relatives_with_results=pigeon.score_relatives),
        "results": results,
        **(relatives(pigeon) if full else EMPTY_RELATIVES),
        "full": full,
        "has_info": credits.has_more_info(pigeon),
        "free": free,
        "access_until": until,
        "lookup_price": settings.CREDITS_LOOKUP,
        "lookup_days": settings.LOOKUP_ACCESS_DAYS,
        "pedigree_price": credits.pedigree_price(user, pigeon) if authenticated else settings.CREDITS_PEDIGREE,
        "redownload_until": credits.free_redownload_until(user, pigeon) if authenticated else None,
        "balance": credits.balance(user) if authenticated else 0,
        "record": None,
        "notes": [],
        "is_owner": bool(user and user.is_authenticated and pigeon.owner_id == user.pk),
    }
    if user and user.is_authenticated:
        data["record"] = LoftBird.objects.filter(user=user, pigeon=pigeon).first()
        if data["record"]:
            data["notes"] = list(PigeonNote.objects.filter(user=user, pigeon=pigeon)[:50])
            data["seasons"] = list(pigeon.season_entries.filter(season__user=user)
                                   .select_related("season", "pair").order_by("-season__year")[:20])
    return data
