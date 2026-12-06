"""Puntuación familiar de 0 a 100 (mismo cálculo que el prototipo).

1. Cada resultado se convierte en un rendimiento: ganar = 100, mitad de tabla ≈ 51,
   paloma perdida = 15 (curva 35 + 65·p², con p = 1 − (puesto − 1)/(palomas − 1)).
2. Se pondera por parentesco (padres, hijos y hermanos 0,5; medios hermanos, abuelos,
   nietos y tíos 0,25; primos 0,125; la propia paloma 1), por tipo de carrera, por
   tamaño del lote (log10 del número de palomas, hasta 1.000), por antigüedad (−15 % al año)
   y por verificación del vínculo (verificado 1; sin prueba 0,5; en disputa o rechazado 0).
3. Puntuación = 50 + Σ(peso·(rendimiento − 50)) / (Σpeso + K). K = 3 evita que un solo
   resultado dispare la puntuación cuando hay pocos datos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from django.db.models import Q
from django.utils import timezone

from .models import Pigeon

WEIGHTS = {
    "self": 1.0,
    "parent": 0.5,
    "child": 0.5,
    "sibling": 0.5,
    "half_sibling": 0.25,
    "grandparent": 0.25,
    "grandchild": 0.25,
    "uncle": 0.25,
    "cousin": 0.125,
}
VERIFY_FACTOR = {
    Pigeon.LinkStatus.VERIFIED: 1.0,
    Pigeon.LinkStatus.PENDING: 0.5,
    Pigeon.LinkStatus.DISPUTED: 0.0,
    Pigeon.LinkStatus.REJECTED: 0.0,
}
TIER_WEIGHT = {"final": 1.5, "national": 1.3, "hotspot": 1.0, "club": 0.7}
K = 3.0
YEARLY_DECAY = 0.85
FIELD_SIZE_ADJUST = True


@dataclass
class ScoreResult:
    score: float
    confidence: float
    results_used: int
    relatives_with_results: int
    by_relation: dict = field(default_factory=dict)


def _ids(qs):
    return list(qs.values_list("id", flat=True))


def family(pigeon: Pigeon) -> dict[int, str]:
    """Parientes de la paloma → relación. Si alguien encaja en dos relaciones, gana la más cercana."""
    rel: dict[int, str] = {}

    def add(ids, relation):
        for pid in ids:
            if pid and pid != pigeon.pk and pid not in rel:
                rel[pid] = relation

    parents = [p for p in (pigeon.sire_id, pigeon.dam_id) if p]
    add(parents, "parent")
    children = _ids(Pigeon.objects.filter(Q(sire_id=pigeon.pk) | Q(dam_id=pigeon.pk)))
    add(children, "child")

    def full_siblings(sire_id, dam_id, exclude_id):
        if not (sire_id and dam_id):
            return []
        return _ids(Pigeon.objects.filter(sire_id=sire_id, dam_id=dam_id).exclude(pk=exclude_id))

    add(full_siblings(pigeon.sire_id, pigeon.dam_id, pigeon.pk), "sibling")
    half_q = Q(pk__in=[])
    if pigeon.sire_id:
        half_q |= Q(sire_id=pigeon.sire_id)
    if pigeon.dam_id:
        half_q |= Q(dam_id=pigeon.dam_id)
    add(_ids(Pigeon.objects.filter(half_q).exclude(pk=pigeon.pk)), "half_sibling")

    parent_rows = list(Pigeon.objects.filter(pk__in=parents).values("id", "sire_id", "dam_id"))
    add([gp for row in parent_rows for gp in (row["sire_id"], row["dam_id"])], "grandparent")
    if children:
        add(_ids(Pigeon.objects.filter(Q(sire_id__in=children) | Q(dam_id__in=children))), "grandchild")
    uncles = []
    for row in parent_rows:
        uncles += full_siblings(row["sire_id"], row["dam_id"], row["id"])
    add(uncles, "uncle")
    if uncles:
        add(_ids(Pigeon.objects.filter(Q(sire_id__in=uncles) | Q(dam_id__in=uncles))), "cousin")
    return rel


def performance(rank: int | None, field_size: int) -> float:
    if not rank:
        return 15.0
    p = 1 - (rank - 1) / (field_size - 1) if field_size > 1 else 1.0
    return 35 + 65 * p * p


def result_weight(tier: str, field_size: int, race_date: date, today: date) -> float:
    years = max(0.0, (today - race_date).days / 365.25)
    lot = min(1.0, math.log10(max(field_size, 10)) / 3) if FIELD_SIZE_ADJUST else 1.0
    return TIER_WEIGHT.get(tier, 1.0) * lot * (YEARLY_DECAY ** years)


def compute_score(pigeon: Pigeon, today: date | None = None) -> ScoreResult:
    from races.models import Race, Result

    today = today or timezone.localdate()
    members = family(pigeon)
    members[pigeon.pk] = "self"
    statuses = dict(Pigeon.objects.filter(pk__in=list(members)).values_list("id", "link_status"))
    own_factor = VERIFY_FACTOR.get(pigeon.link_status, 0.0)

    results = (
        Result.objects.filter(pigeon_id__in=list(members))
        .exclude(race__permission=Race.Permission.NOT_ALLOWED)
        .exclude(race__source_status=Race.SourceStatus.EXCLUDED)
        .select_related("race")
        .only("pigeon_id", "rank", "race__tier", "race__field_size", "race__date")
    )
    total_weight = total_delta = 0.0
    used = 0
    with_results = set()
    groups: dict[str, float] = {}
    for res in results:
        relation = members[res.pigeon_id]
        other_factor = VERIFY_FACTOR.get(statuses.get(res.pigeon_id), 0.0)
        if relation == "self":
            factor = 1.0
        elif relation in ("child", "grandchild"):
            factor = other_factor
        elif relation in ("parent", "grandparent"):
            factor = own_factor
        else:
            factor = min(own_factor, other_factor)
        race = res.race
        weight = WEIGHTS.get(relation, 0.0) * result_weight(race.tier, race.field_size, race.date, today) * factor
        if weight <= 0:
            continue
        delta = (performance(res.rank, race.field_size) - 50) * weight
        total_weight += weight
        total_delta += delta
        groups[relation] = groups.get(relation, 0.0) + delta
        used += 1
        if relation != "self":
            with_results.add(res.pigeon_id)
    denominator = total_weight + K or 1.0
    score = max(0.0, min(100.0, 50 + total_delta / denominator))
    return ScoreResult(
        score=score,
        confidence=total_weight / denominator,
        results_used=used,
        relatives_with_results=len(with_results),
        by_relation={k: v / denominator for k, v in groups.items()},
    )


def update_score(pigeon: Pigeon, today: date | None = None) -> ScoreResult:
    result = compute_score(pigeon, today)
    Pigeon.objects.filter(pk=pigeon.pk).update(
        score=round(result.score, 3), score_confidence=round(result.confidence, 4), score_updated_at=timezone.now()
    )
    return result
