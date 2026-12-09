"""Puntuación familiar de 0 a 100.

1. Cada resultado se convierte en un rendimiento: ganar = 100, mitad de tabla ≈ 51,
   paloma perdida = 15 (curva 35 + 65·p², con p = 1 − (puesto − 1)/(palomas − 1)).
2. Se pondera por parentesco (padres, hijos y hermanos 0,5; medios hermanos, abuelos,
   nietos, tíos y sobrinos 0,25; primos 0,125; la propia paloma 1), por tipo de carrera, por
   tamaño del lote (log10(palomas) ÷ log10(1.000): 1.000 palomas = 1, 10.000 = 1,33; sin tope,
   porque hay derbies de más de 10.000 palomas), por antigüedad (−15 % al año) y por
   verificación del vínculo (verificado 1; sin prueba 0,5; en disputa o rechazado 0).
3. Puntuación = 50 + Σ(peso·(rendimiento − 50)) / (Σpeso + K). K = 3 evita que un solo
   resultado dispare la puntuación cuando hay pocos datos.
   Solo cuentan carreras de al menos 100 palomas (panel): en lotes más pequeños el puesto dice poco.
4. Una paloma solo tiene puntuación si corrió al menos 2 carreras que cuentan (perderse cuenta como carrera),
   o si es reproductora con al menos 2 hijos que corrieron (panel). Si no, sale «sin puntuación».
   Una carrera perdida cuenta en la media: con 4 carreras y una perdida, se promedian las 4.
5. Además de la general, cada paloma tiene una puntuación por distancia (velocidad, medio fondo
   y fondo, con los cortes de la AU) que usa solo las carreras de esa distancia.
6. Desempate del ranking (misma puntuación y confianza): pigeons/tiebreak.py. Nunca la anilla.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from django.db.models import Q
from django.utils import timezone

from .models import Pigeon

# Valores por defecto (iguales al prototipo). Los que se usan de verdad están en el panel:
# Palomas y pedigríes → Parámetros de la puntuación (modelo ScoringConfig).
WEIGHTS = {
    "self": 1.0,
    "parent": 0.5,
    "child": 0.5,
    "sibling": 0.5,
    "half_sibling": 0.25,
    "grandparent": 0.25,
    "grandchild": 0.25,
    "uncle": 0.25,
    "nephew": 0.25,
    "cousin": 0.125,
}
# Ranking de parejas: peso de cada pariente según su relación con la pareja.
PAIR_WEIGHTS = {
    "child": 1.0,         # hijos de los dos
    "half_child": 0.5,    # hijos de uno solo, con otra pareja
    "sibling": 0.5,
    "parent": 0.5,
    "self": 0.5,          # los propios resultados del macho y de la hembra
    "grandchild": 0.25,
    "nephew": 0.25,
    "half_sibling": 0.25,
    "grandparent": 0.25,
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
PAIR_YEARLY_DECAY = 0.90  # ranking actual de parejas: −10 % por temporada…
PAIR_MAX_YEARS = 2  # …hasta 2 temporadas atrás; con 3 o más, esos pichones ya no cuentan para los reproductores
MIN_FIELD_SIZE = 100  # carreras con menos palomas no cuentan para ninguna puntuación
FIELD_SIZE_ADJUST = True
MILES_PER_KM = 1 / 1.609344
# Distancias (millas), con los cortes de la AU: medio fondo por debajo de 350 y fondo desde 350
# (Ace Pigeon y Hall of Fame); velocidad, por debajo de 250 (la carrera «corta» del All Distance Ace).
MIDDLE_FROM_MILES = 250.0
LONG_FROM_MILES = 350.0
DISTANCES = ("sprint", "middle", "long")
STORE_DECIMALS = 4  # 97,5021: con millones de palomas, 2 decimales en pantalla y 4 para desempatar


@dataclass(frozen=True)
class Params:
    weights: dict
    verify: dict
    tiers: dict
    k: float = K
    decay: float = YEARLY_DECAY
    field_adjust: bool = FIELD_SIZE_ADJUST
    field_full: int = 1000
    field_cap: float = 0.0  # tope del factor de lote; 0 = sin tope
    min_field: int = MIN_FIELD_SIZE
    lost: float = 15.0
    manual_limit: float = 10.0
    pair_weights: dict = field(default_factory=lambda: dict(PAIR_WEIGHTS))
    pair_result_k: float = 1.0
    pair_min_children: int = 2
    pair_k: float = 2.0
    pair_decay: float = PAIR_YEARLY_DECAY
    pair_max_years: int = PAIR_MAX_YEARS
    middle_from_miles: float = MIDDLE_FROM_MILES
    long_from_miles: float = LONG_FROM_MILES
    ranking_home_size: int = 10
    complete_coverage: float = 0.90
    max_young_per_pair: int = 14
    min_own_races: int = 2
    min_children_raced: int = 2

    @classmethod
    def defaults(cls):
        return cls(weights=dict(WEIGHTS), verify=dict(VERIFY_FACTOR), tiers=dict(TIER_WEIGHT))

    @classmethod
    def from_config(cls, c):
        return cls(
            weights={"self": c.w_self, "parent": c.w_parent, "child": c.w_child, "sibling": c.w_sibling,
                     "half_sibling": c.w_half_sibling, "grandparent": c.w_grandparent,
                     "grandchild": c.w_grandchild, "uncle": c.w_uncle, "nephew": c.w_nephew,
                     "cousin": c.w_cousin},
            verify={Pigeon.LinkStatus.VERIFIED: 1.0, Pigeon.LinkStatus.PENDING: c.verify_pending,
                    Pigeon.LinkStatus.DISPUTED: 0.0, Pigeon.LinkStatus.REJECTED: 0.0},
            tiers={"final": c.tier_final, "national": c.tier_national, "hotspot": c.tier_hotspot, "club": c.tier_club},
            k=c.smoothing_k, decay=c.yearly_decay, field_adjust=c.field_size_adjust, field_full=c.field_size_full,
            field_cap=c.field_size_cap, min_field=c.min_field_size, lost=c.lost_performance, manual_limit=c.manual_adjust_limit,
            pair_weights={key: getattr(c, f"pair_w_{key}") for key in PAIR_WEIGHTS},
            pair_result_k=c.pair_result_k,
            pair_min_children=c.pair_min_children, pair_k=c.pair_smoothing_k, pair_decay=c.pair_yearly_decay,
            pair_max_years=c.pair_max_years,
            middle_from_miles=c.middle_from_miles, long_from_miles=c.long_from_miles,
            ranking_home_size=c.ranking_home_size, complete_coverage=c.complete_coverage,
            max_young_per_pair=c.max_young_per_pair,
            min_own_races=c.min_own_races, min_children_raced=c.min_children_raced,
        )


def get_params() -> Params:
    """Parámetros vigentes (del panel si existen; si no, los de por defecto). Con caché de 5 minutos."""
    from django.core.cache import cache

    from .models import SCORING_CACHE_KEY, ScoringConfig

    params = cache.get(SCORING_CACHE_KEY)
    if params is None:
        config = ScoringConfig.objects.filter(pk=1).first()
        params = Params.from_config(config) if config else Params.defaults()
        cache.set(SCORING_CACHE_KEY, params, 300)
    return params


@dataclass
class ScoreResult:
    score: float
    confidence: float
    results_used: int
    relatives_with_results: int
    by_relation: dict = field(default_factory=dict)
    by_distance: dict = field(default_factory=dict)  # velocidad / medio fondo / fondo → puntuación o None
    own_races: int = 0  # carreras propias que cuentan (perdidas incluidas)
    children_raced: int = 0  # hijos con alguna carrera que cuenta
    scored: bool = False  # con menos datos, «sin puntuación»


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
    siblings = [pid for pid, relation in rel.items() if relation == "sibling"]
    if siblings:  # sobrinos: hijos de los hermanos completos
        add(_ids(Pigeon.objects.filter(Q(sire_id__in=siblings) | Q(dam_id__in=siblings))), "nephew")
    if uncles:
        add(_ids(Pigeon.objects.filter(Q(sire_id__in=uncles) | Q(dam_id__in=uncles))), "cousin")
    return rel


def performance(rank: int | None, field_size: int, lost: float = 15.0) -> float:
    if not rank:
        return lost
    p = 1 - (rank - 1) / (field_size - 1) if field_size > 1 else 1.0
    return 35 + 65 * p * p


def lot_factor(field_size: int, params: Params) -> float:
    """Tamaño del lote: log10(palomas) ÷ log10(lote de referencia). 100 palomas = 0,67; 1.000 = 1;
    10.000 = 1,33; 50.000 = 1,57. Sin tope (salvo que el panel ponga uno): un derby de 10.000 vale más."""
    if not params.field_adjust:
        return 1.0
    lot = math.log10(max(field_size, 10)) / math.log10(max(params.field_full, 10))
    return min(params.field_cap, lot) if params.field_cap > 0 else lot


def distance_band(distance_km, params: Params | None = None) -> str | None:
    """velocidad («sprint»), medio fondo («middle») o fondo («long»); None si la fuente no da la distancia."""
    if distance_km is None:
        return None
    params = params or Params.defaults()
    miles = round(float(distance_km) * MILES_PER_KM, 1)  # la distancia viene en km con 1 decimal
    if miles >= params.long_from_miles:
        return "long"
    if miles >= params.middle_from_miles:
        return "middle"
    return "sprint"


def result_weight(tier: str, field_size: int, race_date: date, today: date, params: Params | None = None,
                  decay: float | None = None) -> float:
    params = params or Params.defaults()
    if field_size < params.min_field:
        return 0.0  # lote demasiado pequeño: no cuenta
    years = max(0.0, (today - race_date).days / 365.25)
    decay = params.decay if decay is None else decay
    return params.tiers.get(tier, 1.0) * lot_factor(field_size, params) * (decay ** years)


def pair_result_weight(tier: str, field_size: int, race_date: date, today: date, params: Params) -> float:
    """Ranking actual de parejas: −10 % por temporada (año de la carrera) hasta 2 temporadas atrás.
    Los resultados de hace 3 temporadas o más ya no cuentan para los reproductores de este año."""
    seasons = today.year - race_date.year
    if seasons > params.pair_max_years:
        return 0.0
    base = result_weight(tier, field_size, race_date, race_date, params)  # sin antigüedad por días
    return base * (params.pair_decay ** max(0, seasons))


def compute_score(pigeon: Pigeon, today: date | None = None, params: Params | None = None) -> ScoreResult:
    from races.models import Race, Result

    params = params or get_params()
    today = today or timezone.localdate()
    members = family(pigeon)
    members[pigeon.pk] = "self"
    statuses = dict(Pigeon.objects.filter(pk__in=list(members)).values_list("id", "link_status"))
    own_factor = params.verify.get(pigeon.link_status, 0.0)

    results = (
        Result.objects.filter(pigeon_id__in=list(members))
        .exclude(race__permission=Race.Permission.NOT_ALLOWED)
        .exclude(race__source_status=Race.SourceStatus.EXCLUDED)
        .select_related("race")
        .only("pigeon_id", "rank", "race__tier", "race__field_size", "race__date", "race__distance_km")
    )
    total_weight = total_delta = 0.0
    used = 0
    with_results = set()
    groups: dict[str, float] = {}
    bands = {band: [0.0, 0.0] for band in DISTANCES}  # distancia → [Σ peso, Σ peso·(rendimiento − 50)]
    own_races, children_raced = 0, set()
    for res in results:
        relation = members[res.pigeon_id]
        other_factor = params.verify.get(statuses.get(res.pigeon_id), 0.0)
        if relation == "self":
            factor = 1.0
        elif relation in ("child", "grandchild"):
            factor = other_factor
        elif relation in ("parent", "grandparent"):
            factor = own_factor
        else:
            factor = min(own_factor, other_factor)
        race = res.race
        weight = (params.weights.get(relation, 0.0)
                  * result_weight(race.tier, race.field_size, race.date, today, params) * factor)
        if weight <= 0:
            continue
        delta = (performance(res.rank, race.field_size, params.lost) - 50) * weight
        total_weight += weight
        total_delta += delta
        band = distance_band(race.distance_km, params)
        if band:
            bands[band][0] += weight
            bands[band][1] += delta
        groups[relation] = groups.get(relation, 0.0) + delta
        used += 1
        if relation == "self":
            own_races += 1
        elif relation == "child":
            children_raced.add(res.pigeon_id)
        if relation != "self":
            with_results.add(res.pigeon_id)
    denominator = total_weight + params.k or 1.0
    score = max(0.0, min(100.0, 50 + total_delta / denominator))
    return ScoreResult(
        score=score,
        confidence=total_weight / denominator,
        results_used=used,
        relatives_with_results=len(with_results),
        by_relation={k: v / denominator for k, v in groups.items()},
        by_distance={band: (max(0.0, min(100.0, 50 + d / (w + params.k))) if w > 0 else None)
                     for band, (w, d) in bands.items()},
        own_races=own_races,
        children_raced=len(children_raced),
        scored=own_races >= params.min_own_races or len(children_raced) >= params.min_children_raced,
    )


def final_score(computed: float, manual_adjust: float, params: Params) -> float:
    adjust = max(-params.manual_limit, min(params.manual_limit, manual_adjust or 0.0))
    return max(0.0, min(100.0, computed + adjust))


def update_score(pigeon: Pigeon, today: date | None = None) -> ScoreResult:
    """Recalcula y guarda la puntuación (con 4 decimales), su confianza y cuánto cambió."""
    params = get_params()
    result = compute_score(pigeon, today, params)
    row = Pigeon.objects.filter(pk=pigeon.pk).values("score", "manual_adjust", "score_updated_at").first()
    if row is None:
        return result
    new = round(final_score(result.score, row["manual_adjust"], params), STORE_DECIMALS)
    fields = {"score": new, "score_confidence": round(result.confidence, 4), "score_updated_at": timezone.now(),
              "score_results": result.results_used, "score_relatives": result.relatives_with_results,
              "scored": result.scored}
    for band in DISTANCES:
        value = result.by_distance.get(band)
        fields[f"score_{band}"] = None if value is None else round(value, STORE_DECIMALS)
    delta = round(new - row["score"], STORE_DECIMALS)
    if row["score_updated_at"] is not None and abs(delta) >= 0.0001:
        fields["score_delta"] = delta  # la flecha ▲/▼ muestra el último cambio real
    Pigeon.objects.filter(pk=pigeon.pk).update(**fields)
    return result


def refresh_family(pigeon: Pigeon, today: date | None = None) -> int:
    """Recalcula la paloma, a todos sus parientes y las parejas reproductoras a las que afecta."""
    from .pairs import refresh_pairs_of

    ids = [pigeon.pk, *family(pigeon)]
    for member in Pigeon.objects.filter(pk__in=ids).only("id", "link_status", "sire_id", "dam_id"):
        update_score(member, today)
    refresh_pairs_of([pigeon.pk], today)
    return len(ids)
