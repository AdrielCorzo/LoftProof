"""Encontrar una paloma aunque su anilla venga escrita de otra forma.

Tres niveles, del más seguro al más cercano al criador:

1. La clave interna (rings.ring_key): «BE 2025 6100101» y «BE256100101» son la misma.
2. Las variantes guardadas (RingAlias): «AU-2026-CORZ-15» (Benzing) o «15-AU26-CORZO» (Florida Pigeon Derby)
   apuntan a la paloma que el criador registró como «AU 26 015 Corzo Loft». Solo se guardan variantes
   completas, para que nunca apunten a la paloma de otro criador.
3. Dentro del palomar de una cuenta, las anillas cortas que escribe el criador en su libreta («015/26»,
   «005/22»): si entre SUS palomas hay exactamente una con ese número y ese año (y el club no choca), es esa.
   Fuera de su palomar una anilla corta no identifica a nadie, así que no se usa.
"""
from __future__ import annotations

import re

from django.db.models import Q

from .models import Pigeon, RingAlias
from .rings import COUNTRY_ALIASES, US_ORGS, normalize_ring, ring_key, tidy_ring

_TOKENS = re.compile(r"[^\W\d_]+|\d+")
# Palabras que acompañan a la anilla pero no son el club.
GENERIC_WORDS = {"LOFT", "LOFTS", "PALOMAR", "THE", "DE", "Y", "AND"}


def find_pigeon(raw: str, *, for_update: bool = False, is_key: bool = False) -> Pigeon | None:
    """La paloma de esa anilla, por su clave o por una de sus variantes guardadas."""
    key = raw if is_key else ring_key(raw)
    if not key:
        return None
    qs = Pigeon.objects.all()
    if for_update:
        qs = qs.select_for_update()
    pigeon = qs.filter(ring=key).first()
    if pigeon is not None:
        return pigeon
    pigeon_id = RingAlias.objects.filter(key=key).values_list("pigeon_id", flat=True).first()
    return qs.filter(pk=pigeon_id).first() if pigeon_id else None


def alias_owner_ids(raw: str) -> list[int]:
    """Palomas que tienen guardada esa anilla como variante (para sumarlas a una búsqueda)."""
    key = ring_key(raw)
    return list(RingAlias.objects.filter(key=key).values_list("pigeon_id", flat=True)) if key else []


# ---------------------------------------------------------------- variantes completas
def is_complete(raw: str) -> bool:
    """¿La variante identifica una sola paloma en el mundo? País o federación y año; en EE. UU., además el club."""
    result = normalize_ring(raw)
    if not result.ok:
        return False
    parts = result.ring.split("-")
    if parts[0] != "US":
        return True
    letters = [p for p in parts[2:] if p.isalpha() and p not in US_ORGS and p not in GENERIC_WORDS]
    return bool(letters)


def add_alias(pigeon: Pigeon, raw: str, *, source: str = "") -> str:
    """Guarda una variante de la anilla. Devuelve «added», «same» (ya es la suya), «short» (incompleta: no se
    guarda), «taken» (es la anilla o la variante de otra paloma) o «exists» (ya estaba)."""
    text = tidy_ring(raw)
    key = ring_key(text)
    if not key or key == pigeon.ring:
        return "same"
    if not is_complete(text):
        return "short"
    if Pigeon.objects.filter(ring=key).exclude(pk=pigeon.pk).exists():
        return "taken"
    existing = RingAlias.objects.filter(key=key).first()
    if existing:
        return "exists" if existing.pigeon_id == pigeon.pk else "taken"
    RingAlias.objects.create(pigeon=pigeon, raw=text, source=source[:120])
    return "added"


# ---------------------------------------------------------------- anillas cortas dentro del palomar
def ring_signature(raw: str):
    """(año, número, club) de una anilla, venga como venga: «015/26», «AU-2026-CORZ-15», «15-AU26-CORZO»,
    «AU 26 015 Corzo Loft» → (2026, 15, «CORZ…»). None si no se puede saber cuál es el año y cuál el número."""
    tokens = _TOKENS.findall(tidy_ring(raw).upper())
    numbers = [(i, t) for i, t in enumerate(tokens) if t.isdigit()]
    if len(numbers) != 2:
        return None

    def year_shaped(tok):
        return len(tok) == 2 or (len(tok) == 4 and tok[:2] in ("19", "20"))

    year_idx = None
    # El número pegado detrás de la federación o del país es el año: «AU26», «AU 2026», «BE 25».
    for i, tok in numbers:
        if i > 0 and tokens[i - 1] in COUNTRY_ALIASES and year_shaped(tok):
            year_idx = i
            break
    if year_idx is None:
        four = [i for i, t in numbers if len(t) == 4 and t[:2] in ("19", "20")]
        two = [i for i, t in numbers if len(t) == 2]
        if len(four) == 1:
            year_idx = four[0]
        elif len(two) == 1 and all(len(t) >= 3 for i, t in numbers if i != two[0]):
            year_idx = two[0]
        else:
            return None
    year_tok = tokens[year_idx]
    serial_tok = next(t for i, t in numbers if i != year_idx)
    year = int(year_tok)
    if year < 100:
        year += 2000 if year <= 40 else 1900
    club = "".join(t for t in tokens if t.isalpha() and t not in COUNTRY_ALIASES and t not in GENERIC_WORDS)
    return year, int(serial_tok), club


def _clubs_match(a: str, b: str) -> bool:
    """Sin club en alguna de las dos, o una empieza por la otra («CORZ» y «CORZO»)."""
    return not a or not b or a.startswith(b) or b.startswith(a)


def own_match(user, raw: str) -> Pigeon | None:
    """La paloma del palomar de la cuenta que corresponde a una anilla escrita de otra forma, si es una sola."""
    sig = ring_signature(raw)
    if sig is None or user is None or not getattr(user, "pk", None):
        return None
    year, serial, club = sig
    candidates = (Pigeon.objects.filter(Q(owner=user) | Q(loft_records__user=user))
                  .filter(Q(ring__contains=str(serial)) | Q(ring_aliases__raw__contains=str(serial)))
                  .prefetch_related("ring_aliases").distinct())
    found = []
    for pigeon in candidates:
        forms = [pigeon.ring_raw, pigeon.ring, *(a.raw for a in pigeon.ring_aliases.all())]
        for form in forms:
            other = ring_signature(form or "")
            if other and other[0] == year and other[1] == serial and _clubs_match(club, other[2]):
                found.append(pigeon)
                break
    return found[0] if len(found) == 1 else None
