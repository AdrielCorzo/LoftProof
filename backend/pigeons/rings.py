"""Normalización de anillas al formato de LoftProof: PAÍS-AA-NÚMERO.

Es el mismo algoritmo que el prototipo (normRing): acepta la anilla tal como viene
impresa en un pedigrí («12-NL-1999319», «BELG 6219399/11», «BE256100101») y la convierte
a un formato único. Si no la puede interpretar, devuelve la anilla en mayúsculas y
`ok=False`, para que una persona la revise.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Prefijos de país o de federación que aparecen en las anillas → código ISO de 2 letras.
COUNTRY_ALIASES = {
    "BE": "BE", "BEL": "BE", "BELG": "BE", "B": "BE",
    "NL": "NL", "NED": "NL", "NLD": "NL",
    "DE": "DE", "DV": "DE", "D": "DE", "DEU": "DE",
    "GB": "GB", "GBR": "GB", "UK": "GB",
    "FR": "FR", "F": "FR", "FRA": "FR",
    "PL": "PL", "POL": "PL",
    "ES": "ES", "E": "ES", "ESP": "ES",
    "PT": "PT", "P": "PT", "POR": "PT",
    "IT": "IT", "I": "IT", "ITA": "IT",
    "CZ": "CZ", "SK": "SK", "HU": "HU", "RO": "RO", "CH": "CH",
    "DK": "DK", "DAN": "DK", "SE": "SE", "S": "SE",
    "IE": "IE", "IRL": "IE",
    "US": "US", "USA": "US", "AU": "US", "IF": "US", "NPA": "US", "IPB": "US",
    "CU": "CU", "CUB": "CU", "MX": "MX", "MEX": "MX", "PR": "PR",
    "ZA": "ZA", "RSA": "ZA", "SA": "ZA",
    "TW": "TW", "ROC": "TW", "CN": "CN", "CHN": "CN",
}
# En EE. UU. la organización forma parte de la anilla (AU, IF, NPA, IPB) y se conserva.
US_ORGS = {"AU", "IF", "NPA", "IPB"}

_TOKENS = re.compile(r"[A-Z]+|\d+")
_RING_YEAR = re.compile(r"^([A-Z]{1,3})-?(\d{4}|\d{2})-?([A-Z0-9][A-Z0-9-]*)$")


@dataclass(frozen=True)
class RingResult:
    ring: str
    ok: bool


def format_ring(raw: str) -> str:
    """Formato mínimo: mayúsculas y espacios convertidos en guiones."""
    return re.sub(r"\s+", "-", str(raw or "").strip().upper())


def normalize_ring(raw: str) -> RingResult:
    text = str(raw or "").upper().strip()
    if not text:
        return RingResult("", False)
    tokens = _TOKENS.findall(text)
    country_idx = next(
        (i for i, tok in enumerate(tokens) if tok.isalpha() and tok in COUNTRY_ALIASES), -1
    )
    numbers = [(tok, i) for i, tok in enumerate(tokens) if tok.isdigit()]
    if country_idx < 0 or not numbers:
        return RingResult(format_ring(raw), False)

    country = COUNTRY_ALIASES[tokens[country_idx]]
    serial_idx = numbers[-1][1]

    def keep(i: int) -> bool:
        return i != country_idx or tokens[country_idx] in US_ORGS

    year_token = next(
        (
            (tok, i)
            for tok, i in numbers
            if i != serial_idx and (len(tok) == 2 or (len(tok) == 4 and tok[:2] in ("19", "20")))
        ),
        None,
    )
    if year_token:
        year = year_token[0][-2:]
        rest = [tok for i, tok in enumerate(tokens) if i != year_token[1] and keep(i)]
    elif len(numbers) == 1 and len(tokens[serial_idx]) >= 7:
        year = tokens[serial_idx][:2]
        rest = [tok[2:] if i == serial_idx else tok for i, tok in enumerate(tokens) if keep(i)]
    else:
        return RingResult(format_ring(raw), False)
    return RingResult("-".join([country, year, *rest]), True)


def ring_country_year(ring: str) -> tuple[str, int] | None:
    """País y año completo de una anilla ya normalizada («BE-25-6100101» → ("BE", 2025))."""
    match = _RING_YEAR.match(re.sub(r"[\s_]+", "-", str(ring or "").upper().strip()))
    if not match:
        return None
    year = int(match.group(2))
    if year < 100:
        year += 2000 if year <= 40 else 1900
    return match.group(1), year
