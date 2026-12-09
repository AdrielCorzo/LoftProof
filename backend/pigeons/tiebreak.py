"""Desempate de los rankings: misma puntuación (4 decimales) y misma confianza.

Solo deciden resultados de carreras; nunca la anilla. Dos palomas (o dos parejas) nunca comparten puesto:
1. Si compitieron en la misma competencia (por ejemplo, el mismo derby: corrieron alguna carrera juntas),
   gana la que quedó mejor en la última carrera que corrieron las dos. Perderse es peor que cualquier puesto.
   Si en esa carrera quedaron igual (las dos perdidas), decide la carrera común anterior.
2. Si no compitieron juntas (por ejemplo, una en un derby y otra en un club), gana la de mejor resultado en
   su última carrera, valorado con las palomas que compitieron: rendimiento (35 + 65·p²; perdida = 15)
   × factor de lote (log10 palomas ÷ log10 1.000). Así, quedar 5.º entre 3.000 vale más que 5.º entre 200.
   Si es igual, se compara la carrera anterior de cada una, y así hacia atrás.
3. Solo si no tienen ningún resultado distinto (por ejemplo, ninguna corrió) queda el orden de alta (id),
   para que la lista no cambie al recargar.

Cuentan las mismas carreras que en la puntuación: fuente permitida y lote mínimo del panel.
En parejas, los resultados son los de sus pichones declarados a tiempo en la región (pairs.declared_in);
en cada carrera vale el mejor pichón de la pareja.
"""
from __future__ import annotations

from collections import defaultdict
from functools import cmp_to_key

from django.db.models import Q

from .scoring import get_params, lot_factor, performance

MAX_GROUP = 500  # empates más grandes son filas sin datos (todas a 50): se quedan en orden de alta

# resultados de una paloma o pareja: {race_id: (fecha, palomas, mejor puesto o None si se perdió)}


def _counted_results(pigeon_ids, params):
    from races.models import Race, Result

    return (Result.objects.filter(pigeon_id__in=list(pigeon_ids), race__field_size__gte=params.min_field)
            .exclude(race__permission=Race.Permission.NOT_ALLOWED)
            .exclude(race__source_status=Race.SourceStatus.EXCLUDED)
            .values_list("pigeon_id", "race_id", "race__date", "race__field_size", "rank"))


def _best(current, rank):
    if current is None:
        return rank
    if rank is None:
        return current
    return min(current, rank)


def _collect(rows, owner_of):
    """rows: (pigeon_id, race_id, fecha, palomas, puesto) → {dueño: {race_id: (fecha, palomas, mejor puesto)}}."""
    out: dict = defaultdict(dict)
    for pigeon_id, race_id, day, field_size, rank in rows:
        for owner in owner_of.get(pigeon_id, ()):
            races = out[owner]
            if race_id in races:  # parejas: en cada carrera vale su mejor pichón (perdida solo si se perdieron todos)
                races[race_id] = (day, field_size, _best(races[race_id][2], rank))
            else:
                races[race_id] = (day, field_size, rank)
    return out


def pigeon_results(pigeons, params=None) -> dict:
    params = params or get_params()
    ids = [p.pk for p in pigeons]
    return _collect(_counted_results(ids, params), {pid: (pid,) for pid in ids})


def pair_results(pair_scores, params=None) -> dict:
    """Resultados de los pichones declarados a tiempo de cada pareja, en la región de su ranking."""
    from .models import Pigeon
    from .pairs import declared_in

    params = params or get_params()
    rows = list(pair_scores)
    if not rows:
        return {}
    wanted = {(r.sire_id, r.dam_id): r for r in rows}
    q = Q(pk__in=[])
    for sire_id, dam_id in wanted:
        q |= Q(sire_id=sire_id, dam_id=dam_id)
    children = list(Pigeon.objects.filter(q).values_list("id", "sire_id", "dam_id"))
    owner_of: dict = defaultdict(list)
    by_region = defaultdict(list)
    for child_id, sire_id, dam_id in children:
        row = wanted[(sire_id, dam_id)]
        by_region[row.region_id].append((child_id, row))
    declared_on = {}
    for region_id, items in by_region.items():
        region = items[0][1].region
        declared = declared_in(region, [child_id for child_id, _row in items])
        for child_id, row in items:
            if child_id in declared:
                owner_of[child_id].append(row.pk)
                declared_on[child_id] = declared[child_id].declared_on
    raw = [r for r in _counted_results(list(owner_of), params) if r[2] >= declared_on[r[0]]]
    return _collect(raw, owner_of)


def _value(entry, params) -> float:
    _day, field_size, rank = entry
    return performance(rank, field_size, params.lost) * lot_factor(field_size, params)


def compare(a, b, results, params) -> int:
    """<0 si a va delante de b."""
    ra, rb = results.get(a.pk, {}), results.get(b.pk, {})
    shared = sorted(set(ra) & set(rb), key=lambda race_id: (ra[race_id][0], race_id), reverse=True)
    for race_id in shared:  # 1. misma competencia: la última carrera que corrieron las dos
        rank_a, rank_b = ra[race_id][2], rb[race_id][2]
        if rank_a == rank_b:
            continue
        if rank_a is None:
            return 1
        if rank_b is None:
            return -1
        return -1 if rank_a < rank_b else 1
    # 2. competencias distintas: la última carrera de cada una, con las palomas que compitieron
    last_a = sorted(ra.items(), key=lambda kv: (kv[1][0], _value(kv[1], params)), reverse=True)
    last_b = sorted(rb.items(), key=lambda kv: (kv[1][0], _value(kv[1], params)), reverse=True)
    for (_ia, ea), (_ib, eb) in zip(last_a, last_b):
        va, vb = round(_value(ea, params), 6), round(_value(eb, params), 6)
        if va != vb:
            return -1 if va > vb else 1
    if len(last_a) != len(last_b):  # la que tiene más carreras con resultado
        return -1 if len(last_a) > len(last_b) else 1
    return -1 if a.pk < b.pk else (1 if a.pk > b.pk else 0)  # 3. sin ningún resultado distinto


def sort_group(rows, loader, params=None):
    rows = list(rows)
    if len(rows) < 2:
        return rows
    params = params or get_params()
    results = loader(rows, params)
    return sorted(rows, key=cmp_to_key(lambda a, b: compare(a, b, results, params)))


def _key(row, fields):
    return tuple(getattr(row, f) for f in fields)


def _ahead(qs, fields, key) -> int:
    """Filas estrictamente por delante (todos los campos de mayor a menor)."""
    q = Q(pk__in=[])
    for i, name in enumerate(fields):
        q |= Q(**{f: v for f, v in zip(fields[:i], key[:i])}, **{f"{name}__gt": key[i]})
    return qs.filter(q).count()


def _group(qs, fields, key):
    return qs.filter(**dict(zip(fields, key)))


def rank_rows(qs, rows, offset, limit, fields, loader):
    """Ordena una página (rows = qs[offset:offset + limit], qs ordenada por `fields` de mayor a menor e id) con
    el desempate y pone row.position. Los empates que cruzan el borde de la página se ordenan completos, para
    que cada paloma o pareja salga en un solo sitio y siempre en el mismo puesto."""
    rows = list(rows)
    params = get_params()
    out = []
    i, n = 0, len(rows)
    while i < n:
        key = _key(rows[i], fields)
        j = i
        while j < n and _key(rows[j], fields) == key:
            j += 1
        run = rows[i:j]
        touches_edge = (i == 0 and offset > 0) or (j == n and n >= limit)
        if touches_edge:
            group = list(_group(qs, fields, key)[:MAX_GROUP + 1])
            if 1 < len(group) <= MAX_GROUP:
                start = offset + i - _ahead(qs, fields, key)
                run = sort_group(group, loader, params)[start:start + (j - i)]
        elif len(run) > 1:
            run = sort_group(run, loader, params)
        out.extend(run)
        i = j
    for position, row in enumerate(out, start=offset + 1):
        row.position = position
    return out


def position_of(qs, row, fields, loader) -> int:
    """Puesto de una fila en su ranking (ya filtrado), con el desempate."""
    key = _key(row, fields)
    ahead = _ahead(qs, fields, key)
    group = list(_group(qs, fields, key)[:MAX_GROUP + 1])
    if len(group) <= 1:
        return ahead + 1
    if len(group) > MAX_GROUP:
        return ahead + 1 + sum(1 for other in group if other.pk < row.pk)
    ordered = sort_group(group, loader)
    return ahead + 1 + next(i for i, other in enumerate(ordered) if other.pk == row.pk)
