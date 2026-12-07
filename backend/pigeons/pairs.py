"""Ranking de parejas reproductoras por región: macho × hembra, con las palomas declaradas a tiempo.

Qué palomas cuentan en la región R:
- Solo las declaradas como pichón de su pareja (palomar del criador, loft.SeasonBird) en una pareja de
  la región R, con los mismos padres que figuran en LoftProof, ANTES de que empiece en R la temporada de
  pichones de su año (Region.deadline). Así nadie elige qué hijos enseñar después de ver los resultados.
- Una adulta cuenta si se declaró a tiempo cuando era pichón; si no, no cuenta nunca.
- De una paloma que cuenta se usan sus carreras desde el día en que se declaró (nunca las anteriores).
- Un pichón declarado a tiempo que su criador marcó como perdido o muerto, y que no tiene resultados,
  cuenta como perdido (rendimiento de una perdida) en «todos los hijos».

Cómo se calcula (los pesos están en el panel, «Parámetros de la puntuación»):
1. Parientes de la pareja: los del macho y los de la hembra. Cada uno cuenta una sola vez, con su
   parentesco más cercano: hijos de los dos (1), hijos de uno solo, hermanos, padres y los propios
   macho y hembra (0,5), nietos, sobrinos, medios hermanos, abuelos y tíos (0,25), primos (0,125).
2. Para cada pariente que cuenta se calcula su rendimiento medio. Cada resultado vale según el puesto y
   las palomas de la carrera (curva 35 + 65·p²) y pesa según el tipo de carrera, el tamaño del lote y la
   antigüedad. Solo cuentan fuentes permitidas.
3. El peso del pariente = parentesco × verificación del vínculo × fiabilidad W ÷ (W + K_fiabilidad).
4. Puntuación = 50 + Σ peso·(rendimiento − 50) ÷ (Σ peso + K).
5. Dos puntuaciones: «todos los hijos» (con perdidas: la carrera en que se perdió cuenta con rendimiento 15)
   y «sin perdidas» (quita solo esas carreras; un pichón perdido en la final aporta sus carreras anteriores).
   Solo cuentan carreras de al menos 100 palomas.
6. Filas por región, año y carreras (todas, como pichones o como adultas). Año 0 = ranking actual: esta
   temporada y las 2 anteriores, −10 % por temporada; lo de hace 3 o más ya no cuenta. Como pichón =
   carreras hasta el final de su temporada de pichones en la región.
7. Para entrar en el ranking hacen falta al menos 2 pichones de la pareja con resultados (panel).
   «Palomar completo» (ranking principal): los años de esos pichones tienen declaradas casi todas las
   anillas que compró el criador (panel, 90 %).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import PairScore, Pigeon, Region
from .scoring import STORE_DECIMALS, family, final_score, get_params, pair_result_weight, performance, result_weight

IMMEDIATE_LIMIT = 30  # parejas que se recalculan al momento; el resto, el temporizador
ALL, YOUNG, OLD = PairScore.Age.ALL, PairScore.Age.YOUNG, PairScore.Age.OLD
LOST_STATUSES = ("lost", "dead")  # loft.LoftBird.Status


@dataclass(frozen=True)
class Declared:
    """Una paloma declarada a tiempo en la región."""

    season_id: int
    season_year: int
    user_id: int
    declared_on: date
    deadline: date
    young_end: date


def declared_in(region: Region, pigeon_ids) -> dict[int, Declared]:
    """Palomas (de entre estas) declaradas a tiempo como pichón de su pareja en la región."""
    from loft.models import SeasonBird

    ids = list(pigeon_ids)
    if not ids:
        return {}
    rows = (SeasonBird.objects
            .filter(category=SeasonBird.Category.YOUNG, pigeon_id__in=ids, pair__region=region,
                    declared_at__isnull=False, pair__sire_id=F("pigeon__sire_id"), pair__dam_id=F("pigeon__dam_id"))
            .values_list("pigeon_id", "season_id", "season__year", "season__user_id", "declared_at"))
    out: dict[int, Declared] = {}
    for pigeon_id, season_id, year, user_id, declared_at in rows:
        on = timezone.localdate(declared_at)
        deadline = region.deadline(year)
        if on >= deadline:
            continue  # declarada tarde: no cuenta en esta región
        current = out.get(pigeon_id)
        if current is None or (year, on) < (current.season_year, current.declared_on):
            out[pigeon_id] = Declared(season_id, year, user_id, on, deadline, region.young_season(year)[1])
    return out


def marked_lost(declared: dict[int, Declared]) -> set[int]:
    """Las que el criador que las declaró marcó como perdidas o muertas en su palomar."""
    from loft.models import LoftBird

    if not declared:
        return set()
    rows = LoftBird.objects.filter(pigeon_id__in=list(declared), status__in=LOST_STATUSES).values_list(
        "pigeon_id", "user_id")
    return {pid for pid, user_id in rows if declared[pid].user_id == user_id}


def pair_members(sire: Pigeon, dam: Pigeon, params) -> dict[int, tuple[str, float]]:
    """Parientes de la pareja → (parentesco con la pareja, peso sin fiabilidad)."""
    weights = params.pair_weights
    families = ((sire, family(sire)), (dam, family(dam)))
    ids = set(families[0][1]) | set(families[1][1]) | {sire.pk, dam.pk}
    status = dict(Pigeon.objects.filter(pk__in=ids).values_list("id", "link_status"))
    verify = params.verify

    def factor(relation, member_status, other_status):
        own, other = verify.get(member_status, 0.0), verify.get(other_status, 0.0)
        if relation in ("child", "grandchild"):
            return other
        if relation in ("parent", "grandparent"):
            return own
        return min(own, other)

    members: dict[int, tuple[str, float]] = {}
    for pid in ids:
        if pid in (sire.pk, dam.pk):
            members[pid] = ("self", weights["self"])
            continue
        relations = [(member, rel.get(pid)) for member, rel in families]
        if all(r == "child" for _m, r in relations):
            members[pid] = ("child", weights["child"] * verify.get(status.get(pid), 0.0))
            continue
        best = None
        for member, relation in relations:
            if not relation:
                continue
            key = "half_child" if relation == "child" else relation
            weight = weights.get(key, 0.0) * factor(relation, member.link_status, status.get(pid))
            if best is None or weight > best[1]:
                best = (key, weight)
        if best:
            members[pid] = best
    return members


def _coverage(season_ids) -> dict[int, float | None]:
    from loft.models import Season

    return dict(Season.objects.filter(pk__in=list(season_ids)).values_list("id", "ring_coverage"))


def compute_pair(sire_id: int, dam_id: int, region: Region, today: date | None = None, params=None) -> dict:
    """Devuelve {(año, carreras): datos}; año 0 = ranking actual. Solo claves con algún pariente que cuenta."""
    from races.models import Race, Result

    params = params or get_params()
    today = today or timezone.localdate()
    birds = {p.pk: p for p in Pigeon.objects.filter(pk__in=[sire_id, dam_id])}
    if len(birds) < 2:
        return {}
    members = pair_members(birds[sire_id], birds[dam_id], params)
    declared = declared_in(region, [pid for pid, (_k, w) in members.items() if w > 0])
    lost_marks = marked_lost(declared)
    children = Pigeon.objects.filter(sire_id=sire_id, dam_id=dam_id).count()
    children_declared = sum(1 for pid in declared if members[pid][0] == "child")

    # (año, carreras, paloma) → [Σ peso·rendimiento, Σ peso, nº de resultados, lo mismo sin las carreras perdidas…]
    acc = defaultdict(lambda: [0.0, 0.0, 0, 0.0, 0.0])
    results = (Result.objects.filter(pigeon_id__in=list(declared))
               .exclude(race__permission=Race.Permission.NOT_ALLOWED)
               .exclude(race__source_status=Race.SourceStatus.EXCLUDED)
               .values_list("pigeon_id", "rank", "race__tier", "race__field_size", "race__date"))
    with_results = set()
    for pigeon_id, rank, tier, field_size, race_date in results.iterator(chunk_size=5000):
        info = declared[pigeon_id]
        if race_date < info.declared_on:
            continue  # carrera anterior a la declaración: no cuenta
        perf = performance(rank, field_size, params.lost)
        age = YOUNG if race_date <= info.young_end else OLD
        for year, weight in ((0, pair_result_weight(tier, field_size, race_date, today, params)),
                             (race_date.year, result_weight(tier, field_size, race_date, race_date, params))):
            if weight <= 0:
                continue
            for key_age in (ALL, age):
                slot = acc[(year, key_age, pigeon_id)]
                slot[0] += weight * perf
                slot[1] += weight
                slot[2] += 1
                if rank:  # sin puesto = se perdió en esa carrera: fuera de «sin perdidas»
                    slot[3] += weight * perf
                    slot[4] += weight
            with_results.add(pigeon_id)
    for pigeon_id in lost_marks - with_results:
        # Declarado a tiempo, marcado como perdido o muerto y sin resultados: cuenta como una perdida
        # en «todos los hijos» (en «sin perdidas» no aporta nada).
        when = declared[pigeon_id].deadline
        seasons_ago = max(0, today.year - when.year)
        current = params.pair_decay ** seasons_ago if seasons_ago <= params.pair_max_years else 0.0
        for year, weight in ((0, current), (when.year, 1.0)):
            if weight <= 0:
                continue
            for key_age in (ALL, YOUNG):
                slot = acc[(year, key_age, pigeon_id)]
                slot[0] += weight * params.lost
                slot[1] += weight

    def blank():
        return {"w": 0.0, "delta": 0.0, "competitors": 0, "results": 0, "children": 0,
                "w_ret": 0.0, "delta_ret": 0.0, "returned": 0, "children_ret": 0,
                "seasons": set(), "season_ids": set(), "by": defaultdict(lambda: [0, 0.0, 0.0])}

    totals = defaultdict(blank)

    def reliability(w):
        return w / (w + params.pair_result_k) if params.pair_result_k > 0 else 1.0

    for (year, key_age, pigeon_id), (weighted, result_w, n, weighted_ret, result_w_ret) in acc.items():
        relation, base = members[pigeon_id]
        weight = base * reliability(result_w)
        if weight <= 0:
            continue
        member_perf = weighted / result_w  # media de todas sus carreras, también la que se perdió
        is_child = relation == "child"
        t = totals[(year, key_age)]
        t["w"] += weight
        t["delta"] += weight * (member_perf - 50)
        t["competitors"] += 1
        t["results"] += n
        t["children"] += is_child
        if is_child:
            t["seasons"].add(declared[pigeon_id].season_year)
            t["season_ids"].add(declared[pigeon_id].season_id)
        if result_w_ret > 0:  # «sin perdidas»: la media de las carreras en que no se perdió
            weight_ret = base * reliability(result_w_ret)
            t["w_ret"] += weight_ret
            t["delta_ret"] += weight_ret * (weighted_ret / result_w_ret - 50)
            t["returned"] += 1
            t["children_ret"] += is_child
        group = t["by"][relation]
        group[0] += 1
        group[1] += weight
        group[2] += weight * member_perf

    coverage = _coverage({sid for t in totals.values() for sid in t["season_ids"]})
    threshold = params.complete_coverage
    out = {}
    for key, t in totals.items():
        denominator = t["w"] + params.pair_k
        denominator_ret = t["w_ret"] + params.pair_k
        complete = bool(t["season_ids"]) and all(
            coverage.get(sid) is not None and coverage[sid] >= threshold - 1e-9 for sid in t["season_ids"])
        out[key] = {
            "score": 50 + t["delta"] / denominator,
            "confidence": t["w"] / denominator,
            "score_returned": 50 + t["delta_ret"] / denominator_ret if t["returned"] else None,
            "confidence_returned": t["w_ret"] / denominator_ret,
            "competitors": t["competitors"],
            "results": t["results"],
            "children": children,
            "children_competed": t["children"],
            "children_returned": t["children_ret"],
            "children_declared": children_declared,
            "seasons": len(t["seasons"]),
            "complete": complete,
            "breakdown": {rel: {"n": n, "w": round(w, 3), "avg": round(wp / w, 2) if w else 0}
                          for rel, (n, w, wp) in t["by"].items()},
        }
    return out


def declared_regions(sire_id: int, dam_id: int) -> set[int]:
    """Regiones donde algún criador declaró esta pareja."""
    from loft.models import Pair

    return set(Pair.objects.filter(sire_id=sire_id, dam_id=dam_id, region__isnull=False)
               .values_list("region_id", flat=True))


def _children_counts(sire_id: int, dam_id: int, region: Region) -> tuple[int, int]:
    """(hijos registrados, hijos declarados a tiempo en la región)."""
    ids = list(Pigeon.objects.filter(sire_id=sire_id, dam_id=dam_id).values_list("id", flat=True))
    return len(ids), len(declared_in(region, ids))


def _blank_row(row, now):
    row.competitors = row.results = row.children_competed = row.children_returned = 0
    row.children_declared = row.seasons = 0
    row.score, row.confidence, row.breakdown, row.complete = 50.0, 0.0, {}, False
    row.score_returned, row.confidence_returned = None, 0.0
    row.stale, row.updated_at = False, now


@transaction.atomic
def save_pair(sire_id: int, dam_id: int, today: date | None = None) -> int:
    """Recalcula y guarda la pareja en todas sus regiones. Conserva ajustes manuales y «fuera del ranking».
    Devuelve cuántas filas tienen datos."""
    params = get_params()
    regions_declared = declared_regions(sire_id, dam_id)
    region_ids = regions_declared | set(
        PairScore.objects.filter(sire_id=sire_id, dam_id=dam_id).values_list("region_id", flat=True))
    now = timezone.now()
    saved = 0
    for region in Region.objects.filter(pk__in=region_ids):
        existing = {(row.year, row.age): row for row in
                    PairScore.objects.select_for_update().filter(sire_id=sire_id, dam_id=dam_id, region=region)}
        computed = compute_pair(sire_id, dam_id, region, today, params) if region.pk in regions_declared else {}
        for key, data in computed.items():
            year, age = key
            row = existing.pop(key, None) or PairScore(sire_id=sire_id, dam_id=dam_id, region=region, year=year,
                                                      age=age)
            new = round(final_score(data["score"], row.manual_adjust, params), STORE_DECIMALS)
            if row.pk and row.updated_at and abs(new - row.score) >= 0.0001:
                row.score_delta = round(new - row.score, STORE_DECIMALS)
            row.score = new
            row.confidence = round(data["confidence"], 4)
            returned = data["score_returned"]
            row.score_returned = (None if returned is None
                                  else round(final_score(returned, row.manual_adjust, params), STORE_DECIMALS))
            row.confidence_returned = round(data["confidence_returned"], 4)
            row.competitors, row.results, row.children = data["competitors"], data["results"], data["children"]
            row.children_competed, row.children_returned = data["children_competed"], data["children_returned"]
            row.children_declared, row.seasons, row.complete = (data["children_declared"], data["seasons"],
                                                                data["complete"])
            row.breakdown = data["breakdown"]
            row.stale, row.updated_at = False, now
            row.save()
            saved += 1
        head = (0, ALL)
        for key, row in existing.items():
            keep = row.manual_adjust or row.ranking_hidden or (key == head and region.pk in regions_declared)
            if keep:
                # Sin datos no entra en el ranking, pero la pareja declarada no se pierde.
                _blank_row(row, now)
                if key == head:
                    row.children, row.children_declared = _children_counts(sire_id, dam_id, region)
                row.save()
            else:
                row.delete()
        if region.pk in regions_declared and head not in computed and head not in existing:
            row = PairScore(sire_id=sire_id, dam_id=dam_id, region=region, year=0, age=ALL)
            _blank_row(row, now)
            row.children, row.children_declared = _children_counts(sire_id, dam_id, region)
            row.save()
    return saved


def touch_pairs(pigeon_ids) -> list[tuple[int, int]]:
    """Marca como pendientes las parejas a las que afectan estas palomas (son parientes del macho o de la
    hembra) y crea las filas de las parejas declaradas que falten. Devuelve primero las parejas de sus
    padres: son las más afectadas."""
    from loft.models import Pair

    affected: set[int] = set()
    direct: list[tuple[int, int]] = []
    for pigeon in Pigeon.objects.filter(pk__in=list(pigeon_ids)):
        affected |= {pigeon.pk} | set(family(pigeon))
        if pigeon.sire_id and pigeon.dam_id:
            direct.append((pigeon.sire_id, pigeon.dam_id))
    if not affected:
        return []
    ids = list(affected)
    involved = Q(sire_id__in=ids) | Q(dam_id__in=ids)
    PairScore.objects.filter(involved).update(stale=True)
    mark_declared(Pair.objects.filter(involved, region__isnull=False))
    return list(dict.fromkeys(direct))


def mark_declared(loft_pairs) -> None:
    """Crea (pendiente de calcular) la fila general de cada pareja declarada en su región si falta."""
    wanted = set(loft_pairs.values_list("sire_id", "dam_id", "region_id").distinct().order_by())
    if not wanted:
        return
    sires = {s for s, _d, _r in wanted}
    known = set(PairScore.objects.filter(sire_id__in=sires, year=0, age=ALL)
                .values_list("sire_id", "dam_id", "region_id"))
    PairScore.objects.bulk_create(
        [PairScore(sire_id=s, dam_id=d, region_id=r, year=0, age=ALL, stale=True) for s, d, r in wanted - known],
        ignore_conflicts=True)


def touch_pair(sire_id: int, dam_id: int) -> None:
    """Tras crear o borrar una pareja del palomar, o cambiar sus pichones: recalcularla ya."""
    save_pair(sire_id, dam_id)


def stale_heads():
    return (PairScore.objects.filter(year=0, age=ALL, stale=True)
            .values_list("sire_id", "dam_id").distinct().order_by())


def process_stale(limit: int, today: date | None = None, first=()) -> int:
    done = 0
    for sire_id, dam_id in first:
        save_pair(sire_id, dam_id, today)
        done += 1
    for sire_id, dam_id in list(stale_heads()[: max(0, limit - done)]):
        save_pair(sire_id, dam_id, today)
        done += 1
    return done


def refresh_pairs_of(pigeon_ids, today: date | None = None) -> int:
    """Tras un resultado o un cambio de vínculo: recalcula ya las parejas más afectadas y deja el resto
    marcado para el temporizador (una paloma famosa puede tocar a miles de parejas)."""
    direct = touch_pairs(pigeon_ids)
    return process_stale(IMMEDIATE_LIMIT, today, first=direct[:IMMEDIATE_LIMIT])


def discover_pairs():
    """Todas las parejas declaradas en alguna región (para la primera carga o una reconstrucción)."""
    from loft.models import Pair

    return (Pair.objects.filter(region__isnull=False)
            .values_list("sire_id", "dam_id").distinct().order_by())
