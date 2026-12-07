"""Ranking de parejas reproductoras: macho × hembra, según los resultados de TODOS sus parientes.

Cómo se calcula (los pesos están en el panel, «Parámetros de la puntuación»):
1. Parientes de la pareja: los del macho y los de la hembra. Cada uno cuenta una sola vez, con su
   parentesco más cercano: hijos de los dos (1), hijos de uno solo, hermanos, padres y los propios
   macho y hembra (0,5), nietos, sobrinos, medios hermanos, abuelos y tíos (0,25), primos (0,125).
2. Para cada pariente que compitió se calcula su rendimiento medio. Cada resultado vale según el
   puesto y las palomas de la carrera (curva 35 + 65·p²) y pesa según el tipo de carrera, el tamaño
   del lote y la antigüedad. Solo cuentan fuentes permitidas.
3. El peso del pariente = parentesco × verificación del vínculo × fiabilidad. La fiabilidad hace
   que un pariente con muchos resultados pese más que uno con uno solo: W ÷ (W + K_fiabilidad).
4. Se suman los rendimientos y se dividen entre los parientes que compitieron, con prudencia:
   puntuación = 50 + Σ peso·(rendimiento − 50) ÷ (Σ peso + K).
5. Dos puntuaciones generales con la misma fórmula:
   - «todos los hijos»: cuenta todos los resultados, también las carreras en que se perdió (rendimiento 15).
     Un pichón perdido en la final aporta sus carreras anteriores: se promedian todas (80, 72 y 15);
   - «sin perdidas»: quita solo las carreras en que se perdió; ese pichón cuenta con las demás (80 y 72).
   Solo cuentan carreras de al menos 100 palomas.
6. Se guarda el ranking actual (year = 0: −10 % por temporada hasta 2 temporadas atrás; lo de hace 3 o
   más ya no cuenta) y el de cada año de carreras (solo los resultados de ese año, sin antigüedad).
7. Para entrar en el ranking hacen falta al menos 2 pichones de la pareja con resultados (panel).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import PairScore, Pigeon
from .scoring import STORE_DECIMALS, family, final_score, get_params, pair_result_weight, performance, result_weight

IMMEDIATE_LIMIT = 30  # parejas que se recalculan al momento; el resto, el temporizador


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


def compute_pair(sire_id: int, dam_id: int, today: date | None = None, params=None) -> dict:
    """Devuelve {año: datos}; año 0 = ranking actual. Solo años con algún pariente que compitió."""
    from races.models import Race, Result

    params = params or get_params()
    today = today or timezone.localdate()
    birds = {p.pk: p for p in Pigeon.objects.filter(pk__in=[sire_id, dam_id])}
    if len(birds) < 2:
        return {}
    members = pair_members(birds[sire_id], birds[dam_id], params)
    children = Pigeon.objects.filter(sire_id=sire_id, dam_id=dam_id).count()

    # (año, paloma) → [Σ peso·rendimiento, Σ peso, nº de resultados, lo mismo sin las carreras perdidas…]
    acc = defaultdict(lambda: [0.0, 0.0, 0, 0.0, 0.0])
    results = (Result.objects.filter(pigeon_id__in=[pid for pid, (_k, w) in members.items() if w > 0])
               .exclude(race__permission=Race.Permission.NOT_ALLOWED)
               .exclude(race__source_status=Race.SourceStatus.EXCLUDED)
               .values_list("pigeon_id", "rank", "race__tier", "race__field_size", "race__date"))
    for pigeon_id, rank, tier, field_size, race_date in results.iterator(chunk_size=5000):
        perf = performance(rank, field_size, params.lost)
        for year, weight in ((0, pair_result_weight(tier, field_size, race_date, today, params)),
                             (race_date.year, result_weight(tier, field_size, race_date, race_date, params))):
            if weight <= 0:
                continue
            slot = acc[(year, pigeon_id)]
            slot[0] += weight * perf
            slot[1] += weight
            slot[2] += 1
            if rank:  # sin puesto = se perdió en esa carrera: fuera de «sin perdidas»
                slot[3] += weight * perf
                slot[4] += weight

    def blank():
        return {"w": 0.0, "delta": 0.0, "competitors": 0, "results": 0, "children": 0,
                "w_ret": 0.0, "delta_ret": 0.0, "returned": 0, "children_ret": 0,
                "by": defaultdict(lambda: [0, 0.0, 0.0])}

    totals = defaultdict(blank)
    def reliability(w):
        return w / (w + params.pair_result_k) if params.pair_result_k > 0 else 1.0

    for (year, pigeon_id), (weighted, result_w, n, weighted_ret, result_w_ret) in acc.items():
        relation, base = members[pigeon_id]
        weight = base * reliability(result_w)
        if weight <= 0:
            continue
        member_perf = weighted / result_w  # media de todas sus carreras, también la que se perdió
        is_child = relation == "child"
        t = totals[year]
        t["w"] += weight
        t["delta"] += weight * (member_perf - 50)
        t["competitors"] += 1
        t["results"] += n
        t["children"] += is_child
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

    out = {}
    for year, t in totals.items():
        denominator = t["w"] + params.pair_k
        denominator_ret = t["w_ret"] + params.pair_k
        out[year] = {
            "score": 50 + t["delta"] / denominator,
            "confidence": t["w"] / denominator,
            "score_returned": 50 + t["delta_ret"] / denominator_ret if t["returned"] else None,
            "confidence_returned": t["w_ret"] / denominator_ret,
            "competitors": t["competitors"],
            "results": t["results"],
            "children": children,
            "children_competed": t["children"],
            "children_returned": t["children_ret"],
            "breakdown": {rel: {"n": n, "w": round(w, 3), "avg": round(wp / w, 2) if w else 0}
                          for rel, (n, w, wp) in t["by"].items()},
        }
    return out


@transaction.atomic
def save_pair(sire_id: int, dam_id: int, today: date | None = None) -> int:
    """Recalcula y guarda todos los años de una pareja. Conserva ajustes manuales y «fuera del ranking»."""
    params = get_params()
    computed = compute_pair(sire_id, dam_id, today, params)
    existing = {row.year: row for row in PairScore.objects.select_for_update().filter(sire_id=sire_id, dam_id=dam_id)}
    now = timezone.now()
    for year, data in computed.items():
        row = existing.pop(year, None) or PairScore(sire_id=sire_id, dam_id=dam_id, year=year)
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
        row.breakdown = data["breakdown"]
        row.stale, row.updated_at = False, now
        row.save()
    for row in existing.values():
        if row.year == 0 or row.manual_adjust or row.ranking_hidden:
            # La fila general se conserva (sin datos no entra en el ranking): así no se pierde la pareja.
            row.competitors = row.results = row.children_competed = row.children_returned = 0
            row.score, row.confidence, row.breakdown = 50.0, 0.0, {}
            row.score_returned, row.confidence_returned = None, 0.0
            row.stale, row.updated_at = False, now
            row.save()
        else:
            row.delete()  # ese año ya no tiene parientes que compitieron
    return len(computed)


def touch_pairs(pigeon_ids) -> list[tuple[int, int]]:
    """Marca como pendientes las parejas a las que afectan estas palomas (son parientes del macho o de la
    hembra) y crea las que falten. Devuelve primero las parejas de sus padres: son las más afectadas."""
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
    known = set(PairScore.objects.filter(involved, year=0).values_list("sire_id", "dam_id"))
    pairs = set(Pigeon.objects.filter(involved, sire__isnull=False, dam__isnull=False)
                .values_list("sire_id", "dam_id").distinct().order_by())
    PairScore.objects.bulk_create([PairScore(sire_id=s, dam_id=d, year=0, stale=True) for s, d in pairs - known],
                                  ignore_conflicts=True)
    return list(dict.fromkeys(direct))


def process_stale(limit: int, today: date | None = None, first=()) -> int:
    done = 0
    for sire_id, dam_id in first:
        save_pair(sire_id, dam_id, today)
        done += 1
    pending = (PairScore.objects.filter(year=0, stale=True).order_by("updated_at", "id")
               .values_list("sire_id", "dam_id")[: max(0, limit - done)])
    for sire_id, dam_id in list(pending):
        save_pair(sire_id, dam_id, today)
        done += 1
    return done


def refresh_pairs_of(pigeon_ids, today: date | None = None) -> int:
    """Tras un resultado o un cambio de vínculo: recalcula ya las parejas más afectadas y deja el resto
    marcado para el temporizador (una paloma famosa puede tocar a miles de parejas)."""
    direct = touch_pairs(pigeon_ids)
    return process_stale(IMMEDIATE_LIMIT, today, first=direct[:IMMEDIATE_LIMIT])


def discover_pairs():
    """Todas las parejas con hijos registrados (para la primera carga o una reconstrucción)."""
    return (Pigeon.objects.filter(sire__isnull=False, dam__isnull=False)
            .values_list("sire_id", "dam_id").distinct().order_by())
