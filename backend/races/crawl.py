"""Encontrar solas las carreras de una fuente organizada por temporadas.

Sirve para webs donde se elige la temporada en un desplegable y sale una tabla de eventos, cada uno con
su enlace a los resultados (por ejemplo Victoria Falls). Cómo es cada web se indica en la configuración
de la fuente, clave "crawl":

    {"crawl": {"list_url": "https://…/results.php?opt=1",   # página con el desplegable y la tabla
               "season_field": "seasonId",                  # nombre del desplegable de temporadas
               "results_href": "opt=1&id=",                 # trozo que llevan los enlaces a resultados
               "country": "ZW",                             # país donde se vuela la carrera
               "race_prefix": "Victoria Falls"}}            # comienzo del nombre de cada carrera

Solo se importan carreras de más de RACE_MIN_DISTANCE_KM (100 millas): final, hot spots y las demás
carreras («Race 7»), que cuentan como carrera normal. Los vuelos de entrenamiento no se importan nunca.
Un evento que no se sabe clasificar, o del que no se lee la fecha o la distancia, se deja fuera y se
avisa, para que una persona decida.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from html.parser import HTMLParser

from django.conf import settings

from . import fetch
from .models import ImportJob, Race
from .outline import _join, choice_url, outline

TRAINING = re.compile(r"\btrain|\btoss|entrenamiento|\bloft[\s-]*fly|\bsingle[\s-]*up", re.I)
SEMI_FINAL = re.compile(r"\b(semi|pre)[\s-]*final", re.I)
FINAL = re.compile(r"\bfinal\b", re.I)
HOTSPOT = re.compile(r"\bhot[\s-]*spot|\bhs[\s-]*\d", re.I)
RACE = re.compile(r"\brace\b|\bcarrera\b|\bvlucht\b|\bwedvlucht\b|\bflight\b", re.I)
_DISTANCE = re.compile(r"(\d{1,4}(?:[.,]\d{1,3})?)\s*(km|kms|kilometers?|kil[oó]metros?|mi|miles?|millas?)\b", re.I)
KM_PER_MILE = Decimal("1.609344")

_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %B %Y", "%d %b %Y",
                 "%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y", "%d-%b-%Y", "%d-%B-%Y")
_DATE_CANDIDATES = re.compile(
    r"\d{4}[-/]\d{1,2}[-/]\d{1,2}"
    r"|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}"
    r"|\d{1,2}[\s-][A-Za-z]{3,9}[\s-]\d{4}"
    r"|[A-Za-z]{3,9}\s\d{1,2},?\s\d{4}"
)


def classify(name: str) -> str | None:
    """Tipo de carrera según su nombre: final, hotspot, club (carrera normal), "training" o None si no está claro."""
    if TRAINING.search(name):
        return "training"
    if SEMI_FINAL.search(name):
        return None
    if FINAL.search(name):
        return Race.Tier.FINAL
    if HOTSPOT.search(name):
        return Race.Tier.HOTSPOT
    if RACE.search(name):
        return Race.Tier.CLUB
    return None


def read_distance(text: str) -> Decimal | None:
    """Kilómetros de un texto como «81km», «350,5 km» o «200 miles»."""
    match = _DISTANCE.search(text or "")
    if not match:
        return None
    number = Decimal(match.group(1).replace(",", "."))
    if match.group(2).lower().startswith(("mi", "mil")):
        number *= KM_PER_MILE
    return number.quantize(Decimal("0.1"))


def min_distance_km() -> Decimal:
    return Decimal(str(settings.RACE_MIN_DISTANCE_KM)).quantize(Decimal("0.1"))


def read_date(text: str) -> date | None:
    for candidate in _DATE_CANDIDATES.findall(text or ""):
        candidate = re.sub(r"\s+", " ", candidate.replace(",", ", ")).replace(" ,", ",").strip()
        for pattern in _DATE_FORMATS:
            try:
                return datetime.strptime(candidate, pattern).date()
            except ValueError:
                continue
    return None


class _Rows(HTMLParser):
    """Filas de tabla con el texto de cada celda y los enlaces que llevan."""

    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url, self.rows = url, []
        self._row = self._cell = self._href = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = {"cells": [], "links": []}
            self.rows.append(self._row)
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "a" and self._row is not None:
            self._href = _join(self.url, dict(attrs).get("href") or "")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row["cells"].append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "a" and self._href is not None:
            if self._href:
                self._row["links"].append(self._href)
            self._href = None
        elif tag == "tr":
            self._row = self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


@dataclass
class Event:
    season: str
    name: str
    url: str = ""
    day: date | None = None
    tier: str | None = None
    distance_km: Decimal | None = None
    state: str = ""          # new, queued, imported, training, short, unknown, no_date, no_distance
    detail: str = ""


def season_events(text: str, url: str, results_href: str, season: str) -> list[Event]:
    parser = _Rows(url)
    parser.feed(text)
    parser.close()
    events, seen = [], set()
    distance_column = None
    for row in parser.rows:
        header = [re.sub(r"[^a-z]", "", c.casefold()) for c in row["cells"]]
        found = next((i for i, key in enumerate(header) if key.startswith("dist")), None)
        if found is not None and not row["links"]:
            distance_column = found
            continue
        link = next((href for href in row["links"] if results_href in href), "")
        if not link or link in seen:
            continue
        seen.add(link)
        cells = [c for c in row["cells"] if c]
        day = next((d for d in map(read_date, cells) if d), None)
        name = next((c for c in cells if read_date(c) is None), "") or (cells[0] if cells else "")
        # La distancia sale de la columna «Distance». Sin cabecera, de la última celda que la diga
        # (la de la distancia va después de la del lugar de suelta, que a veces también lleva kilómetros).
        if distance_column is not None:
            distance = read_distance(row["cells"][distance_column]) if distance_column < len(row["cells"]) else None
        else:
            distance = next((d for d in map(read_distance, reversed(cells[1:])) if d), None)
        events.append(Event(season=season, name=name[:120], url=link, day=day, tier=classify(name),
                            distance_km=distance))
    return events


def settings_for(source) -> dict:
    crawl = (source.config or {}).get("crawl") or {}
    missing = [key for key in ("list_url", "season_field", "results_href", "country") if not crawl.get(key)]
    if missing:
        raise ValueError(f"A la fuente le falta la configuración de rastreo: {', '.join(missing)}.")
    return crawl


def seasons(source, fetcher=None, jar=None) -> list[tuple[str, str]]:
    """Las temporadas del desplegable: [(valor, nombre)]."""
    crawl = settings_for(source)
    fetcher = fetcher or fetch.fetch
    text = fetcher(crawl["list_url"], source.base_url, jar=jar)
    found = outline(text, crawl["list_url"], source.base_url)
    select = next((s for s in found.selects if s["name"] == crawl["season_field"]), None)
    return [(value, label) for value, label in select["options"]] if select else []


def discover(source, wanted: list[str] | None = None, fetcher=None) -> list[Event]:
    """Lee la tabla de eventos de cada temporada pedida (valores del desplegable; None = todas) y clasifica
    cada evento.

    Todas las páginas se leen en la misma sesión: la web recuerda la temporada en una cookie.
    """
    crawl = settings_for(source)
    fetcher = fetcher or fetch.fetch
    jar = fetch.new_session()
    page_url = crawl["list_url"]
    text = fetcher(page_url, source.base_url, jar=jar)
    labels = {}
    events: list[Event] = []
    if wanted is None:
        found = outline(text, page_url, source.base_url)
        select = next((s for s in found.selects if s["name"] == crawl["season_field"]), None)
        wanted = [value for value, _ in select["options"]] if select else []
    for value in wanted:
        found = outline(text, page_url, source.base_url)
        select = next((s for s in found.selects if s["name"] == crawl["season_field"]), None)
        labels = dict(select["options"]) if select else labels
        page_url = choice_url(found, crawl["season_field"], value)
        text = fetcher(page_url, source.base_url, jar=jar)
        label = re.sub(r"^\W*season\s*", "", labels.get(value, value), flags=re.I).strip() or value
        events += season_events(text, page_url, crawl["results_href"], label)
    mark(events)
    return events


def mark(events: list[Event]):
    urls = [e.url for e in events]
    imported = set(Race.objects.filter(source_url__in=urls).values_list("source_url", flat=True))
    queued = set(ImportJob.objects.filter(url__in=urls, status__in=[ImportJob.Status.QUEUED, ImportJob.Status.RUNNING,
                                                                     ImportJob.Status.DONE])
                 .values_list("url", flat=True))
    minimum = min_distance_km()
    for event in events:
        if event.tier == "training":
            event.state = "training"
        elif event.tier is None:
            event.state, event.detail = "unknown", "no se sabe si es carrera"
        elif event.distance_km is None:
            event.state, event.detail = "no_distance", "no se leyó la distancia"
        elif event.distance_km <= minimum:
            event.state = "short"
        elif event.url in imported:
            event.state = "imported"
        elif event.url in queued:
            event.state = "queued"
        elif event.day is None:
            event.state, event.detail = "no_date", "no se leyó la fecha"
        else:
            event.state = "new"


def requeue(events: list[Event]) -> int:
    """Vuelve a poner en cola las carreras ya importadas (por ejemplo, tras mejorar la lectura de anillas).
    Lo pide el administrador: se reimportan aunque hayan pasado los días de actualización (force)."""
    urls = [e.url for e in events if e.state == "imported" or (e.state == "queued")]
    return ImportJob.objects.filter(url__in=urls).exclude(status=ImportJob.Status.RUNNING).exclude(
        status=ImportJob.Status.QUEUED).update(status=ImportJob.Status.QUEUED, error="", force=True)


def queue(source, events: list[Event]) -> list[ImportJob]:
    crawl = settings_for(source)
    prefix = crawl.get("race_prefix") or source.name
    jobs = [ImportJob(source=source, url=e.url, race_name=f"{prefix} {e.season} · {e.name}"[:200], race_date=e.day,
                      tier=e.tier, country=crawl["country"].strip().upper(), organizer=source.name[:160],
                      distance_km=e.distance_km)
            for e in events if e.state == "new"]
    return ImportJob.objects.bulk_create(jobs)
