"""Cómo se muestra el directorio en cada país: nombre, cómo se llaman sus regiones y cuáles son, moneda, unidad de
distancia, federaciones y el aviso propio del país.

Un país que no está aquí funciona igual: sale con su código, la región se escribe a mano y las distancias van en
kilómetros. Para añadir uno, copia un bloque de PROFILES.
"""
from dataclasses import dataclass, field

from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky",
    "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota",
    "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "PR": "Puerto Rico", "RI": "Rhode Island",
    "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
CA_PROVINCES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NT": "Northwest Territories", "NU": "Nunavut",
    "ON": "Ontario", "PE": "Prince Edward Island", "QC": "Quebec", "SK": "Saskatchewan", "YT": "Yukon",
}
MX_STATES = {
    "AGU": "Aguascalientes", "BCN": "Baja California", "BCS": "Baja California Sur", "CAM": "Campeche",
    "CHP": "Chiapas", "CHH": "Chihuahua", "CMX": "Ciudad de México", "COA": "Coahuila", "COL": "Colima",
    "DUR": "Durango", "GUA": "Guanajuato", "GRO": "Guerrero", "HID": "Hidalgo", "JAL": "Jalisco", "MEX": "México",
    "MIC": "Michoacán", "MOR": "Morelos", "NAY": "Nayarit", "NLE": "Nuevo León", "OAX": "Oaxaca", "PUE": "Puebla",
    "QUE": "Querétaro", "ROO": "Quintana Roo", "SLP": "San Luis Potosí", "SIN": "Sinaloa", "SON": "Sonora",
    "TAB": "Tabasco", "TAM": "Tamaulipas", "TLA": "Tlaxcala", "VER": "Veracruz", "YUC": "Yucatán", "ZAC": "Zacatecas",
}

SYMBOLS = {"USD": "$", "CAD": "CA$", "MXN": "MX$", "EUR": "€", "GBP": "£", "ZAR": "R", "AUD": "A$", "THB": "฿"}
CURRENCIES = [(code, code) for code in ("USD", "CAD", "MXN", "EUR", "GBP", "ZAR", "AUD", "THB", "CNY", "TWD", "PLN")]


@dataclass(frozen=True)
class Profile:
    code: str
    name: object
    region_label: object = _("Región")
    regions: dict = field(default_factory=dict)
    currency: str = "USD"
    miles: bool = False            # la distancia se da primero en millas
    language: str = "en"           # idioma en el que se escribe al organizador
    bodies: tuple = ()             # federaciones del país, tal como se las conoce allí
    note: object = ""              # aviso propio del país en la ficha de un one loft


PROFILES = {p.code: p for p in (
    Profile("US", _("Estados Unidos"), _("Estado"), US_STATES, "USD", True, "en",
            ("AU (American Racing Pigeon Union)", "IF (International Federation of American Homing Pigeon Fanciers)"),
            _("En Estados Unidos lo habitual es pagar la percha (perch fee) al enviar cada pichón y la activación "
              "después de la carrera o entrenamiento de activación. El pichón que no se activa deja de competir.")),
    Profile("CA", _("Canadá"), _("Provincia"), CA_PROVINCES, "CAD", False, "en",
            ("CU (Canadian Racing Pigeon Union)",)),
    Profile("MX", _("México"), _("Estado"), MX_STATES, "MXN", False, "es"),
    Profile("PR", _("Puerto Rico"), _("Municipio"), {}, "USD", True, "es"),
    Profile("CU", _("Cuba"), _("Provincia"), {}, "USD", False, "es"),
    Profile("ES", _("España"), _("Provincia"), {}, "EUR", False, "es"),
    Profile("PT", _("Portugal"), _("Distrito"), {}, "EUR", False, "en"),
    Profile("BE", _("Bélgica"), _("Provincia"), {}, "EUR", False, "en"),
    Profile("NL", _("Países Bajos"), _("Provincia"), {}, "EUR", False, "en"),
    Profile("DE", _("Alemania"), _("Estado federado"), {}, "EUR", False, "en"),
    Profile("FR", _("Francia"), _("Región"), {}, "EUR", False, "en"),
    Profile("IT", _("Italia"), _("Región"), {}, "EUR", False, "en"),
    Profile("PL", _("Polonia"), _("Voivodato"), {}, "EUR", False, "en"),
    Profile("HU", _("Hungría"), _("Condado"), {}, "EUR", False, "en"),
    Profile("GB", _("Reino Unido"), _("Condado"), {}, "GBP", True, "en", ("RPRA (Royal Pigeon Racing Association)",)),
    Profile("ZA", _("Sudáfrica"), _("Provincia"), {}, "ZAR", False, "en"),
    Profile("ZW", _("Zimbabue"), _("Provincia"), {}, "USD", False, "en"),
    Profile("TH", _("Tailandia"), _("Provincia"), {}, "THB", False, "en"),
    Profile("AU", _("Australia"), _("Estado"), {}, "AUD", False, "en"),
    Profile("CN", _("China"), _("Provincia"), {}, "CNY", False, "en"),
    Profile("TW", _("Taiwán"), _("Condado"), {}, "TWD", False, "en"),
)}


def profile(code) -> Profile:
    code = (code or "").upper()
    return PROFILES.get(code) or Profile(code, code)


def country_name(code) -> str:
    return str(profile(code).name)


def region_name(country, region) -> str:
    """«FL» → «Florida» en los países con lista; en los demás, lo que se escribió."""
    return profile(country).regions.get((region or "").upper(), region or "")


def region_slug(country, region) -> str:
    region = (region or "").strip()
    if region.upper() in profile(country).regions:
        return region.lower()
    return slugify(region)


def region_from_slug(country, slug) -> str:
    """El código de la región a partir de su dirección, solo en los países con lista."""
    code = (slug or "").upper()
    return code if code in profile(country).regions else ""


def money(amount, currency) -> str:
    """150 USD → «$150»; 250 EUR → «250 €»; 1234.5 USD → «$1,234.50»."""
    if amount is None:
        return ""
    text = f"{amount:,.2f}"
    if text.endswith(".00"):
        text = text[:-3]
    symbol = SYMBOLS.get(currency)
    if currency == "EUR":
        return f"{text} €"
    return f"{symbol}{text}" if symbol else f"{text} {currency}"


def distance(km, country) -> str:
    """563 km en Estados Unidos → «350 mi (563 km)»; en el resto, «563 km (350 mi)»."""
    if km is None:
        return ""
    km = float(km)
    miles = km / 1.609344
    if profile(country).miles:
        return f"{miles:,.0f} mi ({km:,.0f} km)"
    return f"{km:,.0f} km ({miles:,.0f} mi)"
