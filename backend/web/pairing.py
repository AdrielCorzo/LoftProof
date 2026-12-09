"""Lo que enseña la página «Emparejar»: la consanguinidad del pichón que saldría de un macho y una hembra,
sus antepasados comunes, cuánto pedigrí se conoce, el perfil por distancia de los dos y lo que ya criaron.
Con una sola paloma, las candidatas del palomar de la cuenta.

Solo con palomas que la cuenta ve completas (suyas, de su palomar o desbloqueadas con un crédito):
así la página no enseña el árbol de una paloma ajena. El cálculo está en pigeons/kinship.py.
"""
from __future__ import annotations

from django.conf import settings
from django.db.models import Avg, Count, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from credits import services as credits
from loft import deadlines
from loft.models import LoftBird, Pair, Season
from loft.profile import relation_label
from pigeons import kinship
from pigeons.lookup import find_pigeon, own_match
from pigeons.models import PairScore, Pigeon, ranking_order
from pigeons.scoring import family

from .faq import _num

MALE, FEMALE = Pigeon.Sex.MALE, Pigeon.Sex.FEMALE
OPTIONS_LIMIT = 400
COMMON_SHOWN = 12
GENERATIONS_SHOWN = 6
MATES_SHOWN = 3
BY_COI = "consanguinidad"

BAND_LABELS = {
    kinship.LOW: gettext_lazy("Baja"),
    kinship.MODERATE: gettext_lazy("Moderada"),
    kinship.HIGH: gettext_lazy("Alta"),
    kinship.VERY_HIGH: gettext_lazy("Muy alta"),
}
BAND_CHIPS = {kinship.LOW: "ok", kinship.MODERATE: "pend", kinship.HIGH: "bad", kinship.VERY_HIGH: "bad"}
BAND_NOTES = {
    kinship.LOW: gettext_lazy("Cruce abierto: en el pedigrí conocido comparten poco o nada."),
    kinship.MODERATE: gettext_lazy("Cría en línea: refuerza la sangre de los antepasados que comparten."),
    kinship.HIGH: gettext_lazy("Consanguinidad cerrada, como emparejar medios hermanos o más."),
    kinship.VERY_HIGH: gettext_lazy("Tan cerrada como emparejar padre con hija o hermanos completos."),
}
GENERATION_NAMES = {
    2: gettext_lazy("Abuelos"), 3: gettext_lazy("Bisabuelos"), 4: gettext_lazy("Tatarabuelos"),
}
DISTANCES = (("sprint", gettext_lazy("Velocidad")), ("middle", gettext_lazy("Medio fondo")),
             ("long", gettext_lazy("Fondo")))
# Posición en la escala de la página: cada tramo ocupa un cuarto del ancho.
SCALE = ((0.0, 0.0), (0.0625, 25.0), (0.125, 50.0), (0.25, 75.0), (0.5, 100.0))


def reference_rows():
    """Parejas conocidas para comparar el resultado: (porcentaje ya escrito, quiénes)."""
    return [
        (_num(25), _("Padre con hija, madre con hijo o hermanos completos")),
        (_num(12.5), _("Medios hermanos, abuelo con nieta o tío con sobrina")),
        (_num(6.25), _("Primos hermanos")),
        (_num(1.56), _("Primos segundos")),
    ]


def scale_ticks():
    return [_num(stop * 100) for stop, _position in SCALE]


def scale_position(coi: float) -> float:
    for (low, start), (high, end) in zip(SCALE, SCALE[1:]):
        if coi <= high:
            return round(start + (end - start) * (coi - low) / (high - low), 1)
    return 100.0


def find(user, ring: str):
    """(paloma, estado): «ok», «missing» (no está en LoftProof) o «locked» (existe, pero la cuenta no la ve completa)."""
    pigeon = find_pigeon(ring)
    if pigeon is None or not credits.can_see_full(user, pigeon):
        # «015/26» en la libreta del criador es su «AU 26 015 Corzo Loft» si es la única que encaja.
        pigeon = own_match(user, ring) or pigeon
    if pigeon is None:
        return None, "missing"
    return pigeon, "ok" if credits.can_see_full(user, pigeon) else "locked"


def loft_options(user) -> dict:
    """Las palomas activas del palomar, para proponerlas al escribir. Sin sexo, salen en las dos listas."""
    rows = (LoftBird.objects.filter(user=user, status=LoftBird.Status.ACTIVE)
            .values_list("pigeon__ring", "pigeon__ring_raw", "pigeon__name", "pigeon__sex")
            .order_by("-pigeon__year", "pigeon__ring")[:OPTIONS_LIMIT])
    sires, dams = [], []
    for ring, raw, name, sex in rows:
        option = (raw or ring, name)
        if sex != FEMALE:
            sires.append(option)
        if sex != MALE:
            dams.append(option)
    return {"sires": sires, "dams": dams}


def arrange(first: Pigeon, second: Pigeon):
    """Pone al macho primero. Devuelve (macho, hembra, se intercambiaron, problema)."""
    if first.pk == second.pk:
        return first, second, False, _("Escribe dos palomas distintas.")
    if first.sex and first.sex == second.sex:
        both = _("machos") if first.sex == MALE else _("hembras")
        return first, second, False, _("Las dos figuran como %(sex)s. Si una está mal, corrígela en su ficha.") % {
            "sex": both}
    if first.sex == FEMALE or second.sex == MALE:
        return second, first, True, ""
    return first, second, False, ""


def _score(pigeon, attr="score"):
    """La puntuación, o None si detrás no hay ningún resultado (50 solo significa «sin datos»)."""
    if not pigeon.score_results:
        return None
    return getattr(pigeon, attr)


def _profile(sire, dam):
    rows = []
    best = {}
    for key, label in (("", _("General")), *DISTANCES):
        attr = f"score_{key}" if key else "score"
        values = [_score(sire, attr), _score(dam, attr)]
        both = all(value is not None for value in values)
        rows.append({"label": label, "sire": values[0], "dam": values[1],
                     "mean": sum(values) / 2 if both else None})
        if key:
            for who, value in zip(("sire", "dam"), values):
                if value is not None and value > best.get(who, (0, 0.0))[1]:
                    best[who] = (label, value)
    note = ""
    if len(best) == 2:
        sire_best, dam_best = str(best["sire"][0]).lower(), str(best["dam"][0]).lower()
        note = (_("Los dos puntúan mejor en %(d)s.") % {"d": sire_best} if sire_best == dam_best
                else _("El macho puntúa mejor en %(a)s y la hembra en %(b)s.") % {"a": sire_best, "b": dam_best})
    return {"rows": rows, "note": note, "has_data": any(r["sire"] is not None or r["dam"] is not None for r in rows),
            "sire_results": sire.score_results, "dam_results": dam.score_results}


def _children(**filters):
    with_data = Q(score_results__gt=0)
    return Pigeon.objects.filter(**filters).aggregate(
        n=Count("id"), scored=Count("id", filter=with_data), mean=Avg("score", filter=with_data))


def _other_mates(pigeon, role, mate_role, partner):
    """Con quién más crió: las mejores parejas por la puntuación media de sus hijos."""
    children = Pigeon.objects.filter(**{role: pigeon, f"{mate_role}__isnull": False}).exclude(**{mate_role: partner})
    with_data = Q(score_results__gt=0)
    groups = list(children.values(mate_role).annotate(
        n=Count("id"), scored=Count("id", filter=with_data), mean=Avg("score", filter=with_data)))
    groups.sort(key=lambda g: (g["mean"] is None, -(g["mean"] or 0), -g["n"], g[mate_role]))
    mates = Pigeon.objects.only("id", "ring", "ring_raw", "name").in_bulk([g[mate_role] for g in groups[:MATES_SHOWN]])
    rows = []
    for group in groups[:MATES_SHOWN]:
        mate = mates[group[mate_role]]
        rings = (pigeon.ring, mate.ring) if role == "sire" else (mate.ring, pigeon.ring)
        rows.append({"mate": mate, "n": group["n"], "scored": group["scored"], "mean": group["mean"],
                     "url": reverse("web:pair", args=rings)})
    return {"mates": len(groups), "children": sum(g["n"] for g in groups), "rows": rows}


def _history(sire, dam):
    together = _children(sire=sire, dam=dam)
    has_page = together["n"] > 0 or PairScore.objects.filter(sire=sire, dam=dam, region__active=True).exists()
    return {
        "together": together,
        "pair_url": reverse("web:pair", args=[sire.ring, dam.ring]) if has_page else "",
        "sire": _other_mates(sire, "sire", "dam", dam),
        "dam": _other_mates(dam, "dam", "sire", sire),
    }


def _saving(user, sire, dam):
    """Dónde guardar la pareja en el palomar, y hasta cuándo cuenta para el ranking de la región."""
    mine = (Pair.objects.filter(season__user=user, sire=sire, dam=dam).select_related("season")
            .order_by("-season__year").first())
    open_dates = [d for d in deadlines.for_dashboard() if d.is_open]
    deadline = open_dates[0] if open_dates else None
    year = deadline.year if deadline else timezone.localdate().year
    out = {"mine": mine, "deadline": deadline, "year": year, "url": "", "has_year": False}
    if mine:
        out["url"] = f"{reverse('web:season', args=[mine.season.year])}#pareja-{mine.number}"
    elif Season.objects.filter(user=user, year=year).exists():
        query = urlencode({"macho": sire.ring_display, "hembra": dam.ring_display})
        out.update(has_year=True, url=f"{reverse('web:season', args=[year])}?{query}#np-h")
    else:
        out["url"] = reverse("web:seasons")
    return out


def _checks(user, sire, dam, mating, relation):
    """Avisos antes de emparejar, del más serio al más leve: (clase del chip, texto)."""
    checks = []
    if mating.band == kinship.VERY_HIGH:
        checks.append(("bad", _("Consanguinidad muy alta. Piénsalo dos veces: en cruces tan cerrados salen a la luz "
                                "con más facilidad los defectos que la línea lleva escondidos.")))
    if relation:
        checks.append(("pend", relation))
    for pigeon, role in ((sire, _("macho")), (dam, _("hembra"))):
        if not pigeon.sex:
            checks.append(("pend", _("No sabemos el sexo de %(ring)s; la tomamos como %(role)s. Indícalo en su "
                                     "ficha.") % {"ring": pigeon.ring_display, "role": role}))
    statuses = dict(LoftBird.objects.filter(user=user, pigeon__in=[sire, dam]).values_list("pigeon_id", "status"))
    labels = dict(LoftBird.Status.choices)
    for pigeon in (sire, dam):
        status = statuses.get(pigeon.pk)
        if status and status != LoftBird.Status.ACTIVE:
            checks.append(("pend", _("%(ring)s figura como «%(status)s» en tu palomar.") % {
                "ring": pigeon.ring_display, "status": str(labels[status]).lower()}))
    if mating.reliability == "low":
        checks.append(("pend", _("Faltan muchos antepasados en estos pedigríes. La consanguinidad real puede ser "
                                 "mayor que la calculada: sube los pedigríes que falten.")))
    if mating.disputed_links:
        checks.append(("pend", _("Hay vínculos en disputa en estos pedigríes. Cuentan en el cálculo mientras no "
                                 "se resuelvan.")))
    if mating.loops:
        checks.append(("bad", _("Hay un error en los datos: una paloma figura como antepasada de sí misma. "
                                "Escríbenos a %(email)s para corregirlo.") % {"email": settings.CONTACT_EMAIL}))
    if mating.truncated:
        checks.append(("pend", _("El pedigrí es muy grande y no se cargó entero: las generaciones más lejanas "
                                 "pueden faltar.")))
    return checks


def report(user, sire: Pigeon, dam: Pigeon) -> dict:
    mating = kinship.analyze(sire.pk, dam.pk)
    kin = family(sire).get(dam.pk)
    relation = (_("La hembra es %(rel)s del macho.") % {"rel": str(relation_label(kin, FEMALE)).lower()}
                if kin else "")
    common = mating.common
    shown = (common or [])[:COMMON_SHOWN]
    birds = Pigeon.objects.only("id", "ring", "ring_raw", "name", "sex", "year").in_bulk([c.pigeon_id for c in shown])
    levels = mating.completeness
    return {
        "sire": sire, "dam": dam, "mating": mating,
        "coi": mating.coi * 100, "coi_verified": mating.coi_verified * 100,
        "verified_differs": abs(mating.coi - mating.coi_verified) >= 0.00005,
        "band_label": BAND_LABELS[mating.band], "band_chip": BAND_CHIPS[mating.band],
        "band_note": BAND_NOTES[mating.band], "position": scale_position(mating.coi),
        "sire_inbreeding": mating.sire_inbreeding * 100, "dam_inbreeding": mating.dam_inbreeding * 100,
        "common": [{"pigeon": birds[c.pigeon_id], "share": c.share * 100, "contribution": c.contribution * 100,
                    "sire_generation": c.sire_generation, "dam_generation": c.dam_generation,
                    "sire_paths": c.sire_paths, "dam_paths": c.dam_paths, "inbreeding": c.inbreeding * 100}
                   for c in shown],
        "common_total": len(common) if common is not None else None,
        "common_more": max(0, len(common or []) - len(shown)),
        "levels": [{"generation": g, "name": GENERATION_NAMES.get(g, ""), "pct": round(levels[g - 1] * 100)}
                   for g in range(2, min(GENERATIONS_SHOWN, len(levels)) + 1)],
        "pedigree_generations": mating.generations + 1,
        "profile": _profile(sire, dam),
        "history": _history(sire, dam),
        "saving": _saving(user, sire, dam),
        "checks": _checks(user, sire, dam, mating, relation),
    }


def candidates(user, focus: Pigeon, as_sire: bool, order: str = "") -> dict:
    """Las palomas activas del palomar con las que se podría emparejar, con la consanguinidad de cada pareja."""
    wanted = FEMALE if as_sire else MALE
    mine = LoftBird.objects.filter(user=user, status=LoftBird.Status.ACTIVE).exclude(pigeon=focus)
    records = mine.filter(pigeon__sex=wanted).select_related("pigeon").order_by(*ranking_order("pigeon__"))
    total = records.count()
    birds = [record.pigeon for record in records[:settings.PAIRING_CANDIDATES]]
    values = kinship.coi_with_each(focus.pk, [bird.pk for bird in birds])
    rows = []
    for bird in birds:
        coi = values.get(bird.pk)
        pair = (focus, bird) if as_sire else (bird, focus)
        rows.append({
            "pigeon": bird, "coi": None if coi is None else coi * 100,
            "band_label": BAND_LABELS[kinship.band(coi)] if coi is not None else "",
            "band_chip": BAND_CHIPS[kinship.band(coi)] if coi is not None else "",
            "url": f"{reverse('web:pairing')}?{urlencode({'macho': pair[0].ring_display, 'hembra': pair[1].ring_display})}",
        })
    by_coi = order == BY_COI
    if by_coi:
        rows.sort(key=lambda row: (row["coi"] is None, row["coi"] or 0.0, -row["pigeon"].score, row["pigeon"].ring))
    field = "macho" if as_sire else "hembra"
    base = f"{reverse('web:pairing')}?{urlencode({field: focus.ring_display})}"
    return {
        "focus": focus, "as_sire": as_sire, "rows": rows, "total": total, "shown": len(rows),
        "no_sex": mine.filter(pigeon__sex="").count(), "by_coi": by_coi,
        "score_url": base, "coi_url": f"{base}&orden={BY_COI}",
    }
