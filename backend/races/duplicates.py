"""Carreras duplicadas: la misma carrera publicada en dos webs (la del derby y un agregador, por ejemplo).

Una carrera solo puede contar una vez. Al importar se busca otra carrera ya guardada que sea la misma:

1. Misma fecha (± 1 día, por husos horarios o porque una web pone la fecha de llegada).
2. Y además una de estas dos pruebas:
   a) Resultados: comparten al menos 10 palomas, que son al menos el 60 % de la carrera más pequeña, y
      en al menos el 80 % de ellas el puesto es el mismo (± 1). Una paloma no puede correr dos carreras
      distintas el mismo día con los mismos puestos: es la prueba más fuerte.
      Si las dos tienen resultados (10 o más) y casi no comparten palomas, son carreras distintas.
   b) Si alguna aún no tiene resultados suficientes: nombre parecido, misma distancia (± 2 %) y mismo tamaño
      de lote (± 5 %).

La que se importó primero queda como original. La otra se guarda con «duplicada de» y excluida, así que no
cuenta en ninguna puntuación (todas las consultas ya excluyen las carreras excluidas). Si la duplicada dice
cuántas palomas se enjaularon y la original no, la original se queda con el número mayor.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import timedelta
from difflib import SequenceMatcher

from .models import Race, Result

DATE_WINDOW_DAYS = 1
MIN_COMMON = 10
MIN_COMMON_SHARE = 0.60
MIN_SAME_RANK_SHARE = 0.80
DISTANCE_TOLERANCE = 0.02
FIELD_TOLERANCE = 0.05
NAME_SIMILARITY = 0.75
_NOISE = re.compile(r"\b(the|race|carrera|results?|resultados?|one|loft|derby|\d{4})\b")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().casefold()
    text = _NOISE.sub(" ", re.sub(r"[^a-z0-9]+", " ", text))
    return " ".join(text.split())


def similar_names(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    if na in nb or nb in na:
        return True
    return SequenceMatcher(None, na, nb).ratio() >= NAME_SIMILARITY


def _close(a, b, tolerance) -> bool:
    if a is None or b is None:
        return a is None and b is None
    a, b = float(a), float(b)
    return abs(a - b) <= tolerance * max(a, b, 1.0)


def same_results(a: Race, b: Race) -> bool | None:
    """True/False si hay bastantes palomas en común para decidirlo; None si no se puede saber así."""
    ranks_a = dict(Result.objects.filter(race=a, inferred=False).values_list("pigeon_id", "rank"))
    ranks_b = dict(Result.objects.filter(race=b, inferred=False).values_list("pigeon_id", "rank"))
    common = set(ranks_a) & set(ranks_b)
    smaller = min(len(ranks_a), len(ranks_b))
    if len(common) < MIN_COMMON:
        # Las dos tienen resultados de sobra pero casi ninguna paloma en común: son carreras distintas.
        return False if smaller >= MIN_COMMON else None
    if len(common) < MIN_COMMON_SHARE * smaller:
        return False
    same = sum(1 for pid in common
               if (ranks_a[pid] is None and ranks_b[pid] is None)
               or (ranks_a[pid] is not None and ranks_b[pid] is not None and abs(ranks_a[pid] - ranks_b[pid]) <= 1))
    return same >= MIN_SAME_RANK_SHARE * len(common)


def is_duplicate(a: Race, b: Race) -> bool:
    if abs((a.date - b.date).days) > DATE_WINDOW_DAYS:
        return False
    by_results = same_results(a, b)
    if by_results is not None:
        return by_results
    return (similar_names(a.name, b.name) and _close(a.distance_km, b.distance_km, DISTANCE_TOLERANCE)
            and _close(a.field_size, b.field_size, FIELD_TOLERANCE))


def candidates(race: Race):
    window = timedelta(days=DATE_WINDOW_DAYS)
    return (Race.objects.filter(date__range=(race.date - window, race.date + window), duplicate_of__isnull=True)
            .exclude(pk=race.pk).exclude(source_status=Race.SourceStatus.EXCLUDED).order_by("pk"))


def find_original(race: Race) -> Race | None:
    """La carrera ya guardada de la que esta es copia (la más antigua), o None."""
    for other in candidates(race):
        if other.pk < race.pk and is_duplicate(race, other):
            return other
    return None


def check(race: Race) -> Race | None:
    """Marca la carrera como duplicada si lo es (o la libera si ya no lo es). Devuelve la original o None."""
    original = find_original(race)
    if original is None:
        if race.duplicate_of_id:
            race.duplicate_of = None
            race.source_status = Race.SourceStatus.IMPORTED
            race.save(update_fields=["duplicate_of", "source_status"])
        return None
    race.duplicate_of = original
    race.source_status = Race.SourceStatus.EXCLUDED
    race.save(update_fields=["duplicate_of", "source_status"])
    if race.field_size > original.field_size:
        original.field_size = race.field_size
        original.save(update_fields=["field_size"])
    return original
