"""Consanguinidad del pichón que saldría de un macho y una hembra, antes de emparejarlos.

El coeficiente de consanguinidad (COI, la F de Wright) es la probabilidad de que el pichón reciba de sus
dos padres la misma copia de un gen porque los dos la heredaron del mismo antepasado. Es igual al
parentesco (coancestría) entre el macho y la hembra:

    f(a, a) = ½ · (1 + F_a)                              F_a = f(padre de a, madre de a)
    f(a, b) = ½ · (f(padre de a, b) + f(madre de a, b))  con «a» la más joven de las dos

Da lo mismo que la fórmula de los caminos: por cada antepasado común A y cada par de caminos
macho → A y hembra → A que no compartan ninguna otra paloma, (½)^(n1 + n2 + 1) · (1 + F_A).
Con esa suma se reparte el total entre los antepasados comunes (common_ancestors).

Qué vínculos cuentan:
- Todos los declarados menos los rechazados. Aparte se repite el cálculo solo con vínculos verificados.
- Un antepasado que falta cuenta como si no fuera pariente de nadie, así que el resultado es un mínimo.
  Por eso se devuelve también cuánto pedigrí se conoce en cada generación (completeness).

Límites (config/security.py): generaciones que se cargan por encima de cada padre y máximo de antepasados.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from django.conf import settings

from .models import Pigeon

VERIFIED = Pigeon.LinkStatus.VERIFIED
REJECTED = Pigeon.LinkStatus.REJECTED
DISPUTED = Pigeon.LinkStatus.DISPUTED

# Tramos del resultado (fracción, no porcentaje). Referencias: 25 % = padre × hija o hermanos completos;
# 12,5 % = medios hermanos; 6,25 % = primos hermanos.
LOW, MODERATE, HIGH, VERY_HIGH = "low", "moderate", "high", "very_high"
BANDS = ((0.25, VERY_HIGH), (0.125, HIGH), (0.0625, MODERATE))
PAIR_BUDGET = 300_000  # pares de palomas que se comparan como mucho en un cálculo
CANDIDATES_FACTOR = 5  # al comparar una paloma con muchas candidatas se cargan más antepasados a la vez
MAX_COMMON = 400  # con más antepasados comunes no se reparte el total entre ellos


class TooComplex(Exception):
    """El pedigrí cargado es demasiado grande para calcularlo en una visita."""


def band(coi: float) -> str:
    for threshold, name in BANDS:
        if coi >= threshold - 1e-12:
            return name
    return LOW


@dataclass
class Ancestry:
    """Las palomas de partida y sus antepasados. Quien no está en `parents` no tiene padres conocidos."""

    parents: dict[int, tuple[int | None, int | None]]
    status: dict[int, str]
    rank: dict[int, int]  # un antepasado siempre tiene un número menor que sus descendientes
    truncated: bool = False  # se llegó al máximo de antepasados y quedaron ramas sin cargar
    loops: int = 0  # vínculos descartados: una paloma figuraba como antepasada de sí misma
    rejected: int = 0  # palomas con el vínculo rechazado: sus padres no cuentan

    def verified_parents(self) -> dict[int, tuple[int | None, int | None]]:
        return {pid: pair for pid, pair in self.parents.items() if self.status.get(pid) == VERIFIED}


def load_ancestry(root_ids, generations: int | None = None, max_nodes: int | None = None) -> Ancestry:
    """Una consulta por generación, sea cual sea el número de palomas de partida."""
    generations = settings.PAIRING_GENERATIONS if generations is None else generations
    max_nodes = settings.PAIRING_MAX_ANCESTORS if max_nodes is None else max_nodes
    frontier = [pid for pid in dict.fromkeys(root_ids) if pid]
    seen = set(frontier)
    out = Ancestry(parents={}, status={}, rank={})
    for _level in range(generations):
        if not frontier:
            break
        rows = Pigeon.objects.filter(pk__in=frontier).values_list("id", "sire_id", "dam_id", "link_status")
        frontier = []
        for pid, sire_id, dam_id, link_status in rows:
            out.status[pid] = link_status
            if link_status == REJECTED:
                out.rejected += bool(sire_id or dam_id)
                continue
            if sire_id == dam_id:
                dam_id = None  # dato imposible: no puede ser padre y madre a la vez
            if not (sire_id or dam_id):
                continue
            out.parents[pid] = (sire_id, dam_id)
            for parent in (sire_id, dam_id):
                if parent and parent not in seen:
                    seen.add(parent)
                    if len(seen) > max_nodes:
                        out.truncated = True  # la paloma cuenta, pero ya no se buscan sus padres
                    else:
                        frontier.append(parent)
    _rank(out, seen)
    return out


def _rank(ancestry: Ancestry, nodes) -> None:
    """Numera las palomas de antepasados a descendientes. Si los datos tienen un ciclo, lo corta."""
    parents, rank = ancestry.parents, ancestry.rank
    open_, done = set(), set()
    for start in nodes:
        if start in done:
            continue
        open_.add(start)
        stack = [(start, iter(parents.get(start, ())))]
        while stack:
            node, pending = stack[-1]
            for parent in pending:
                if not parent or parent in done:
                    continue
                if parent in open_:
                    sire_id, dam_id = parents[node]
                    parents[node] = (None if sire_id == parent else sire_id, None if dam_id == parent else dam_id)
                    ancestry.loops += 1
                    continue
                open_.add(parent)
                stack.append((parent, iter(parents.get(parent, ()))))
                break
            else:
                open_.discard(node)
                done.add(node)
                rank[node] = len(rank)
                stack.pop()


class Kinship:
    """Parentesco entre dos palomas del mismo árbol cargado, con memoria de lo ya calculado."""

    def __init__(self, parents, rank, budget: int = PAIR_BUDGET):
        self.parents, self.rank, self.budget = parents, rank, budget
        self.memo: dict[tuple[int, int], float] = {}

    def _key(self, a, b):
        # La más joven primero: es la que se sustituye por sus padres.
        return (a, b) if self.rank[a] >= self.rank[b] else (b, a)

    def between(self, a, b) -> float:
        if not a or not b:
            return 0.0
        root = self._key(a, b)
        memo, parents = self.memo, self.parents
        stack = [root]
        while stack:
            key = stack[-1]
            if key in memo:
                stack.pop()
                continue
            young, other = key
            sire_id, dam_id = parents.get(young, (None, None))
            if young == other:
                needs = [self._key(sire_id, dam_id)] if sire_id and dam_id else []
            else:
                needs = [self._key(parent, other) for parent in (sire_id, dam_id) if parent]
            missing = [k for k in needs if k not in memo]
            if missing:
                stack.extend(missing)
                continue
            if len(memo) >= self.budget:
                raise TooComplex
            total = sum(memo[k] for k in needs)
            memo[key] = 0.5 * (1 + total) if young == other else 0.5 * total
            stack.pop()
        return memo[root]

    def inbreeding(self, pigeon_id) -> float:
        sire_id, dam_id = self.parents.get(pigeon_id, (None, None))
        return self.between(sire_id, dam_id) if sire_id and dam_id else 0.0


def paths(parents, rank, source) -> dict[int, list]:
    """Antepasados de `source` (y ella misma) → [Σ (½)^n de sus caminos, nº de caminos, generación más cercana]."""
    reach, stack = {source}, [source]
    while stack:
        for parent in parents.get(stack.pop(), ()):
            if parent and parent not in reach:
                reach.add(parent)
                stack.append(parent)
    found = {source: [1.0, 1, 0]}
    for node in sorted(reach, key=rank.__getitem__, reverse=True):  # cada paloma, después de sus descendientes
        weight, count, depth = found[node]
        for parent in parents.get(node, ()):
            if not parent:
                continue
            slot = found.setdefault(parent, [0.0, 0, depth + 1])
            slot[0] += weight / 2
            slot[1] += count
            slot[2] = min(slot[2], depth + 1)
    return found


@dataclass(frozen=True)
class CommonAncestor:
    pigeon_id: int
    contribution: float  # parte del COI que viene de este antepasado
    share: float  # la misma, como fracción del total
    sire_generation: int  # generación del pichón en que aparece por el lado del macho (1 = el propio macho)
    dam_generation: int
    sire_paths: int
    dam_paths: int
    inbreeding: float  # consanguinidad del propio antepasado


def common_ancestors(parents, rank, kinship: Kinship, sire_id, dam_id, sire_paths=None, dam_paths=None):
    """Antepasados comunes con su aporte al COI, de mayor a menor. None si son demasiados para repartirlo."""
    sire_paths = sire_paths or paths(parents, rank, sire_id)
    dam_paths = dam_paths or paths(parents, rank, dam_id)
    shared = sorted(set(sire_paths) & set(dam_paths), key=rank.__getitem__, reverse=True)
    if len(shared) > MAX_COMMON:
        return None
    # Pares de caminos (macho → A, hembra → A) sin ninguna otra paloma en común. A los que sí se cruzan
    # antes, en un antepasado común B más cercano, se les resta: ya están contados en B.
    disjoint: dict[int, float] = {}
    upward = {}
    for ancestor in shared:
        total = sire_paths[ancestor][0] * dam_paths[ancestor][0]
        for nearer, value in disjoint.items():
            link = upward[nearer].get(ancestor)
            if link:
                total -= value * link[0] ** 2
        disjoint[ancestor] = total
        upward[ancestor] = paths(parents, rank, ancestor)
    rows = []
    for ancestor, value in disjoint.items():
        own = kinship.inbreeding(ancestor)
        rows.append((ancestor, value * (1 + own) / 2, own))
    whole = sum(contribution for _a, contribution, _f in rows)
    out = [CommonAncestor(
        pigeon_id=ancestor, contribution=contribution, share=contribution / whole if whole > 0 else 0.0,
        sire_generation=sire_paths[ancestor][2] + 1, dam_generation=dam_paths[ancestor][2] + 1,
        sire_paths=sire_paths[ancestor][1], dam_paths=dam_paths[ancestor][1], inbreeding=own,
    ) for ancestor, contribution, own in rows if contribution > 1e-12]
    out.sort(key=lambda row: (-row.contribution, row.sire_generation + row.dam_generation, row.pigeon_id))
    return out


def completeness(parents, sire_id, dam_id, generations: int) -> list[float]:
    """Fracción de antepasados conocidos del pichón en cada generación: [padres, abuelos, bisabuelos…]."""
    level = {sire_id: 1, dam_id: 1}
    out = [1.0]
    for generation in range(2, generations + 1):
        following: dict[int, int] = {}
        for node, times in level.items():
            for parent in parents.get(node, ()):
                if parent:
                    following[parent] = following.get(parent, 0) + times
        out.append(sum(following.values()) / 2 ** generation)
        level = following
    return out


@dataclass
class Mating:
    coi: float
    coi_verified: float
    band: str
    relationship: float  # parentesco entre el macho y la hembra (R de Wright)
    sire_inbreeding: float
    dam_inbreeding: float
    common: list[CommonAncestor] | None
    completeness: list[float]
    pending_links: int
    disputed_links: int
    rejected_links: int
    loops: int
    truncated: bool
    generations: int
    ancestors: int = 0
    reliability: str = field(default="low")

    @property
    def equivalent_generations(self) -> float:
        return sum(self.completeness)


def _reliability(levels: list[float]) -> str:
    """Alta: abuelos, bisabuelos y tatarabuelos del pichón casi completos. Media: hasta bisabuelos."""
    def known(upto):
        return len(levels) >= upto and all(value >= 0.9 for value in levels[1:upto])

    return "high" if known(4) else "medium" if known(3) else "low"


def related(sire_paths, dam_paths) -> bool:
    return not set(sire_paths).isdisjoint(dam_paths)


def analyze(sire_id: int, dam_id: int, generations: int | None = None) -> Mating:
    generations = settings.PAIRING_GENERATIONS if generations is None else generations
    ancestry = load_ancestry([sire_id, dam_id], generations)
    parents, rank = ancestry.parents, ancestry.rank
    kinship = Kinship(parents, rank)
    sire_paths, dam_paths = paths(parents, rank, sire_id), paths(parents, rank, dam_id)
    coi = kinship.between(sire_id, dam_id) if related(sire_paths, dam_paths) else 0.0
    sire_f, dam_f = kinship.inbreeding(sire_id), kinship.inbreeding(dam_id)
    verified = ancestry.verified_parents()
    coi_verified = coi and Kinship(verified, rank).between(sire_id, dam_id)
    common = common_ancestors(parents, rank, kinship, sire_id, dam_id, sire_paths, dam_paths) if coi else []
    levels = completeness(parents, sire_id, dam_id, generations + 1)
    used = set(sire_paths) | set(dam_paths)
    links = [ancestry.status.get(pid) for pid in used if pid in parents]
    return Mating(
        coi=coi, coi_verified=coi_verified, band=band(coi),
        relationship=2 * coi / ((1 + sire_f) * (1 + dam_f)) ** 0.5,
        sire_inbreeding=sire_f, dam_inbreeding=dam_f, common=common, completeness=levels,
        pending_links=sum(1 for status in links if status == Pigeon.LinkStatus.PENDING),
        disputed_links=sum(1 for status in links if status == DISPUTED),
        rejected_links=ancestry.rejected, loops=ancestry.loops, truncated=ancestry.truncated,
        generations=generations, ancestors=len(used) - 2, reliability=_reliability(levels),
    )


def coi_with_each(focus_id: int, candidate_ids, generations: int | None = None) -> dict[int, float | None]:
    """COI del pichón de `focus_id` con cada candidata. None = no se pudo calcular en esta visita."""
    candidate_ids = [pid for pid in dict.fromkeys(candidate_ids) if pid and pid != focus_id]
    if not candidate_ids:
        return {}
    ancestry = load_ancestry([focus_id, *candidate_ids], generations,
                             settings.PAIRING_MAX_ANCESTORS * CANDIDATES_FACTOR)
    parents, rank = ancestry.parents, ancestry.rank
    focus_paths = paths(parents, rank, focus_id)
    out: dict[int, float | None] = {}
    for candidate in candidate_ids:
        if not related(focus_paths, paths(parents, rank, candidate)):
            out[candidate] = 0.0
            continue
        try:
            out[candidate] = Kinship(parents, rank).between(focus_id, candidate)
        except TooComplex:
            out[candidate] = None
    return out
