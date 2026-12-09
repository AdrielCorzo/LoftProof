"""Palomas perdidas que la web no publica.

Muchas webs de derbies solo publican las palomas que llegaron. Sin esto, una paloma que se pierde no
tendría resultado en esa carrera y no le bajaría la media: el sistema premiaría perderse.

Regla (solo derbies one loft: carreras de tipo hot spot y final de la misma fuente, el mismo organizador y
el mismo año):
- Si una paloma corrió una carrera del derby y no aparece en ninguna de las siguientes, se perdió en la
  siguiente carrera a la última en la que aparece. Se guarda ahí un resultado «perdida» marcado como deducido.
- Si la web de esa carrera ya publica sus perdidas (tiene algún resultado sin puesto que no es deducido), no se
  deduce nada: ahí, no aparecer significa que no se enjauló.
- Si la paloma vuelve a aparecer más tarde (una carrera que se importa después), no se deduce nada.
- Se recalcula entero cada vez que se importa una carrera del derby, así que se corrige solo.
- Las palomas de esa carrera cuentan para el tamaño del lote: si la web no decía cuántas se enjaularon,
  el lote pasa a ser las que llegaron más las perdidas.

En la puntuación, una carrera perdida vale como perdida (rendimiento 15 sobre 100, por debajo del último en
llegar, que tiene 35) y cuenta en la media: con 4 carreras y una perdida, la media es de las 4.
"""
from __future__ import annotations

from collections import defaultdict

from django.db import transaction

from .models import Race, Result

DERBY_TIERS = (Race.Tier.HOTSPOT, Race.Tier.FINAL)


def derby_races(race: Race):
    """Las carreras del mismo derby, por fecha. Vacío si no se puede saber de qué derby es."""
    if race.tier not in DERBY_TIERS or not race.source_id or not (race.organizer or "").strip():
        return Race.objects.none()
    return (Race.objects.filter(source_id=race.source_id, organizer=race.organizer, date__year=race.date.year,
                                tier__in=DERBY_TIERS, duplicate_of__isnull=True)
            .exclude(source_status=Race.SourceStatus.EXCLUDED).order_by("date", "pk"))


@transaction.atomic
def infer_lost(race: Race) -> list[int]:
    """Rehace las perdidas deducidas del derby de esta carrera. Devuelve las palomas afectadas."""
    races = list(derby_races(race))
    if len(races) < 2:
        return []
    ids = [r.pk for r in races]
    before = set(Result.objects.filter(race_id__in=ids, inferred=True).values_list("race_id", "pigeon_id"))
    Result.objects.filter(race_id__in=ids, inferred=True).delete()
    seen = defaultdict(set)  # race_id → palomas publicadas
    publishes_lost = set()
    for race_id, pigeon_id, rank in Result.objects.filter(race_id__in=ids).values_list("race_id", "pigeon_id", "rank"):
        seen[race_id].add(pigeon_id)
        if rank is None:
            publishes_lost.add(race_id)
    last = {}  # paloma → índice de la última carrera del derby en la que aparece
    for index, r in enumerate(races):
        for pigeon_id in seen[r.pk]:
            last[pigeon_id] = index
    new = []
    for pigeon_id, index in last.items():
        if index + 1 >= len(races):
            continue  # apareció en la última carrera del derby: no se perdió
        nxt = races[index + 1]
        if nxt.pk in publishes_lost or not seen[nxt.pk]:
            continue  # la web publica sus perdidas, o esa carrera aún no tiene resultados
        new.append(Result(race=nxt, pigeon_id=pigeon_id, rank=None, inferred=True))
    Result.objects.bulk_create(new, ignore_conflicts=True)
    after = {(r.race_id, r.pigeon_id) for r in new}
    counts = defaultdict(int)
    for r in new:
        counts[r.race_id] += 1
    for r in races:
        entrants = len(seen[r.pk]) + counts[r.pk]
        if entrants > r.field_size:
            r.field_size = entrants
            r.save(update_fields=["field_size"])
    return sorted({pid for _race, pid in before ^ after})
