"""Todo lo que LoftProof sabe de una paloma, para mostrarlo debajo del buscador.

- Puntuación familiar y de qué sale.
- Parientes con su puntuación, separados en vínculos verificados y sin verificar
  (mismo criterio que la puntuación: un pariente solo cuenta entero si el camino está verificado).
- Resultados de la paloma, solo de fuentes permitidas.
- Para el criador: si la paloma es o fue suya, su situación y sus notas privadas.
"""
from __future__ import annotations

from django.db.models import Count, Q
from django.utils.translation import gettext_lazy as _

from pigeons.models import Pigeon
from pigeons.scoring import compute_score, family, get_params
from races.models import Race

from .models import LoftBird, PigeonNote

ORDER = ["parent", "child", "sibling", "half_sibling", "grandparent", "grandchild", "uncle", "cousin"]
GROUP_LABELS = {
    "parent": _("Padres"), "child": _("Hijos"), "sibling": _("Hermanos"), "half_sibling": _("Medios hermanos"),
    "grandparent": _("Abuelos"), "grandchild": _("Nietos"), "uncle": _("Tíos"), "cousin": _("Primos"),
}
LABELS = {
    "parent": (_("Padre"), _("Madre"), _("Progenitor")),
    "child": (_("Hijo"), _("Hija"), _("Hijo/a")),
    "sibling": (_("Hermano"), _("Hermana"), _("Hermano/a")),
    "half_sibling": (_("Medio hermano"), _("Media hermana"), _("Medio hermano/a")),
    "grandparent": (_("Abuelo"), _("Abuela"), _("Abuelo/a")),
    "grandchild": (_("Nieto"), _("Nieta"), _("Nieto/a")),
    "uncle": (_("Tío"), _("Tía"), _("Tío/a")),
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


def build(pigeon: Pigeon, user=None) -> dict:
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

    results = list(allowed_results(pigeon.results.select_related("race")).order_by("-race__date")[:50])
    score = compute_score(pigeon)
    data = {
        "pigeon": pigeon,
        "score": score,
        "results": results,
        "verified": groups(verified),
        "unverified": groups(unverified),
        "n_verified": sum(len(v) for v in verified.values()),
        "n_unverified": sum(len(v) for v in unverified.values()),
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
