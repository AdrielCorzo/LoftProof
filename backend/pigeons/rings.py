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
# Todos los códigos ISO de 2 letras valen como país. Los alias de arriba mandan cuando chocan:
# AU es la organización American Union y SA, Sudáfrica: Australia queda como AUS y Arabia Saudí como KSA.
ISO_COUNTRIES = (
    "AD AE AF AG AI AL AM AO AQ AR AS AT AW AX AZ BA BB BD BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY "
    "BZ CA CC CD CF CG CI CK CL CM CO CR CV CW CX CY DJ DM DO DZ EC EE EG EH ER ET FI FJ FK FM FO GA GD GE "
    "GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT ID IL IM IN IO IQ IR IS JE JM JO JP KE KG "
    "KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ "
    "MR MS MT MU MV MW MY MZ NA NC NE NF NG NI NO NP NR NU NZ OM PA PE PF PG PH PK PM PN PS PW PY QA RE RS "
    "RU RW SB SC SD SG SH SI SJ SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV "
    "TZ UA UG UM UY UZ VA VC VE VG VI VN VU WF WS YE YT ZM ZW"
).split()
# Prefijos de 3 letras y nombres que se ven en las anillas de derbies internacionales.
EXTRA_ALIASES = {
    "QATAR": "QA", "QAT": "QA", "KUWAIT": "KW", "KUW": "KW", "KWT": "KW", "UAE": "AE", "ARE": "AE",
    "KSA": "KSA", "SAU": "KSA", "IRAQ": "IQ", "IRQ": "IQ", "IRAN": "IR", "IRN": "IR", "OMAN": "OM", "OMN": "OM",
    "BHR": "BH", "BAHRAIN": "BH", "JOR": "JO", "SYR": "SY", "LBN": "LB", "ISR": "IL",
    "EGYPT": "EG", "EGY": "EG", "ZIM": "ZW", "ZWE": "ZW", "ZAF": "ZA", "KEN": "KE", "NGR": "NG", "MAR": "MA",
    "ALG": "DZ", "DZA": "DZ", "TUN": "TN",
    "PHIL": "PH", "PHI": "PH", "PHL": "PH", "THAI": "TH", "THA": "TH", "CHINA": "CN", "TPE": "TW", "TWN": "TW",
    "TAIWAN": "TW", "JPN": "JP", "KOR": "KR", "MAS": "MY", "MYS": "MY", "INA": "ID", "IDN": "ID", "VIE": "VN",
    "VNM": "VN", "SGP": "SG", "IND": "IN", "PAK": "PK", "AUS": "AUS", "NZL": "NZ",
    "ARG": "AR", "BRA": "BR", "BRASIL": "BR", "CHI": "CL", "CHL": "CL", "COL": "CO", "PER": "PE", "URU": "UY",
    "URY": "UY", "VEN": "VE", "ECU": "EC", "CUBA": "CU", "PRI": "PR", "DOM": "DO", "MEXICO": "MX", "CAN": "CA",
    "AUT": "AT", "SUI": "CH", "CHE": "CH", "DEN": "DK", "DNK": "DK", "SWE": "SE", "NOR": "NO", "FIN": "FI",
    "CZE": "CZ", "SVK": "SK", "HUN": "HU", "ROM": "RO", "ROU": "RO", "BUL": "BG", "BGR": "BG", "SRB": "RS",
    "CRO": "HR", "HRV": "HR", "SLO": "SI", "SVN": "SI", "LTU": "LT", "LAT": "LV", "LVA": "LV", "EST": "EE",
    "UKR": "UA", "RUS": "RU", "BLR": "BY", "TUR": "TR", "GRE": "GR", "GRC": "GR", "CYP": "CY", "MLT": "MT",
    "GER": "DE", "MOZ": "MZ", "NAM": "NA", "BOT": "BW", "ZAM": "ZM", "ANG": "AO", "GHA": "GH", "SEN": "SN",
    # Nombres de país, en inglés y en el idioma local, como aparecen en las anillas.
    "AUSTRIA": "AT", "OSTERREICH": "AT", "BULGARIA": "BG", "SLOVENIJA": "SI", "SLOVENIA": "SI",
    "MAROC": "MA", "MOROCCO": "MA", "ROMANIA": "RO", "HUNGARY": "HU", "MAGYAR": "HU", "POLSKA": "PL",
    "POLAND": "PL", "SLOVAKIA": "SK", "CZECH": "CZ", "CROATIA": "HR", "HRVATSKA": "HR", "SERBIA": "RS",
    "SRBIJA": "RS", "BOSNIA": "BA", "GREECE": "GR", "HELLAS": "GR", "CYPRUS": "CY", "TURKEY": "TR",
    "TURKIYE": "TR", "PORTUGAL": "PT", "SPAIN": "ES", "ESPANA": "ES", "ITALIA": "IT", "ITALY": "IT",
    "FRANCE": "FR", "GERMANY": "DE", "BELGIUM": "BE", "BELGIE": "BE", "NETHERLANDS": "NL", "HOLLAND": "NL",
    "DENMARK": "DK", "SWEDEN": "SE", "NORWAY": "NO", "FINLAND": "FI", "IRELAND": "IE", "UKRAINE": "UA",
    "RUSSIA": "RU", "LITHUANIA": "LT", "LATVIA": "LV", "ESTONIA": "EE", "MALTA": "MT", "BRAZIL": "BR",
    "ARGENTINA": "AR", "CHILE": "CL", "COLOMBIA": "CO", "PERU": "PE", "URUGUAY": "UY", "VENEZUELA": "VE",
    "ECUADOR": "EC", "CANADA": "CA", "AUSTRALIA": "AUS", "SAUDI": "KSA", "ZIMBABWE": "ZW", "ZAMBIA": "ZM",
    "KENYA": "KE", "NIGERIA": "NG", "ALGERIA": "DZ", "TUNISIA": "TN", "LIBYA": "LY", "JORDAN": "JO",
    "LEBANON": "LB", "SYRIA": "SY", "JAPAN": "JP", "KOREA": "KR", "MALAYSIA": "MY", "INDONESIA": "ID",
    "VIETNAM": "VN", "SINGAPORE": "SG", "INDIA": "IN", "PAKISTAN": "PK", "THAILAND": "TH",
    "PHILIPPINES": "PH", "MOZAMBIQUE": "MZ", "NAMIBIA": "NA", "BOTSWANA": "BW", "ANGOLA": "AO",
    "TANZANIA": "TZ", "UGANDA": "UG", "GHANA": "GH", "SENEGAL": "SN",
}
for _code in ISO_COUNTRIES:
    COUNTRY_ALIASES.setdefault(_code, _code)
for _alias, _code in EXTRA_ALIASES.items():
    COUNTRY_ALIASES.setdefault(_alias, _code)

# Federaciones que forman parte de la anilla y se conservan: las de EE. UU. (AU, IF, NPA, IPB) y la
# Philippine Homing Association (PHA): «PHA 25-1310902» → «PH-25-PHA-1310902».
FEDERATIONS = {"PHA": "PH"}
for _alias, _code in FEDERATIONS.items():
    COUNTRY_ALIASES.setdefault(_alias, _code)
US_ORGS = {"AU", "IF", "NPA", "IPB", *FEDERATIONS}

_TOKENS = re.compile(r"[A-Z]+|\d+")
_RING_YEAR = re.compile(r"^([A-Z]{1,3})-?(\d{4}|\d{2})-?([A-Z0-9][A-Z0-9-]*)$")


def _year_shaped(tok: str) -> bool:
    return len(tok) == 2 or (len(tok) == 4 and tok[:2] in ("19", "20"))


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

    # Formato del Florida Pigeon Derby y otros one loft de EE. UU.: el número va delante y el año pegado a la
    # federación («080-AU26-CORZO», «18-AU26-CORZO»). Se reordena como las demás: «US-26-AU-CORZO-080».
    after = country_idx + 1
    if (tokens[country_idx] in US_ORGS and len(numbers) == 2 and numbers[0][1] < country_idx
            and after < len(tokens) and tokens[after].isdigit() and _year_shaped(tokens[after])):
        serial = numbers[0]
        rest = [tok for i, tok in enumerate(tokens) if i not in (after, serial[1]) and keep(i)]
        return RingResult("-".join([country, tokens[after][-2:], *rest, serial[0]]), True)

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


# Prefijos de 3 letras que se conservan en la anilla, con su código de país de 2 letras.
RING_PREFIX_COUNTRY = {"AUS": "AU", "KSA": "SA"}


MAX_RING_LENGTH = 60
_CUSTOM_TOKENS = re.compile(r"[^\W\d_]+|\d+")


def tidy_ring(raw: str) -> str:
    """La anilla tal como aparece, solo sin espacios de más. Es lo que se enseña en la web y en el PDF."""
    return re.sub(r"\s+", " ", str(raw or "")).strip()[:MAX_RING_LENGTH]


def is_ring(raw: str) -> bool:
    """¿Puede ser una anilla? Las estándar y las personalizadas: basta con que lleve algún número.
    «UNPAID», «-» o un nombre sin números no lo son."""
    text = tidy_ring(raw)
    return bool(text) and len(str(raw or "").strip()) <= MAX_RING_LENGTH and any(c.isdigit() for c in text)


# Códigos provisionales que algunos derbies ponen a las palomas sin anilla publicada: letras del país y
# unas cifras, sin año (KW020, ZA017, KSA023, PHIL006). No son anillas y el mismo código puede ser otra
# paloma en otra temporada o en otro derby, así que no se importan.
_PLACEHOLDER = re.compile(r"^[^\W\d_]{1,6}\s?\d{1,4}$")


def is_placeholder(raw: str) -> bool:
    return bool(_PLACEHOLDER.match(tidy_ring(raw)))


def ring_key(raw: str) -> str:
    """Clave interna para reconocer la misma paloma aunque cada fuente escriba la anilla distinto.

    Las anillas estándar se reducen a PAÍS-AA-NÚMERO («BE 2025 6100101» y «BE256100101» → «BE-25-6100101»).
    Las personalizadas se quedan con sus grupos de letras y de números, en mayúsculas y unidos por guiones,
    sin importar los espacios o signos de cada fuente («KW020» y «kw 020» → «KW-020»). La clave no se
    enseña: solo sirve para buscar, enlazar y no duplicar palomas."""
    result = normalize_ring(raw)
    if result.ok:
        return result.ring
    return "-".join(_CUSTOM_TOKENS.findall(tidy_ring(raw).upper()))


def ring_country_year(ring: str) -> tuple[str, int] | None:
    """País (código de 2 letras) y año completo de una anilla estándar ya normalizada («BE-25-6100101» →
    ("BE", 2025)). Las anillas personalizadas no dicen país ni año: devuelve None."""
    if not normalize_ring(ring).ok:
        return None
    match = _RING_YEAR.match(re.sub(r"[\s_]+", "-", str(ring or "").upper().strip()))
    if not match:
        return None
    year = int(match.group(2))
    if year < 100:
        year += 2000 if year <= 40 else 1900
    country = match.group(1)
    return RING_PREFIX_COUNTRY.get(country, country[:2]), year
