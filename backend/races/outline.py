"""Radiografía de una página de una fuente: tablas, enlaces, formularios, marcos y scripts.

Sirve para preparar la importación de una web nueva sin adivinar. Dice si la tabla de resultados
está en el HTML (y con qué columnas) o si los datos llegan por JavaScript y desde qué dirección.
No guarda nada en la base de datos.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urldefrag, urlencode, urljoin, urlsplit, urlunsplit

from pigeons.rings import normalize_ring

from .fetch import Blocked, same_site
from .parse import detect_columns, html_tables

# Palabras que suelen llevar las páginas de resultados, en varios idiomas.
RESULT_WORDS = ("result", "race", "flight", "final", "hotspot", "hot-spot", "training", "season", "competition",
                "ranking", "ace", "average", "carrera", "clasif", "resultado", "vuelo", "temporada", "uitslag",
                "vlucht", "ergebnis", "klassement", "prijs", "wedvlucht")
_DATA_URL = re.compile(r"""["']([^"'\s<>]*(?:\.php|\.aspx?|\.json|\.csv|/api/|ajax)[^"'\s<>]*)["']""", re.I)
_SCRIPT_ATTRS = ("onclick", "onchange", "data-url", "data-href", "data-src")
MIN_RINGS = 3


@dataclass
class Table:
    index: int
    rows: int
    width: int
    header: list[str]
    columns: dict
    rings: int
    sample: list[list[str]]


@dataclass
class Outline:
    title: str = ""
    tables: list[Table] = field(default_factory=list)
    links: list[tuple[str, str]] = field(default_factory=list)      # (dirección, texto), solo de la misma web
    other_sites: int = 0
    selects: list[dict] = field(default_factory=list)               # {"name", "form", "options": [(valor, texto)]}
    # {"action", "method", "fields": [nombres para mostrar], "hidden": {nombre: valor}, "selects": [nombres]}
    forms: list[dict] = field(default_factory=list)
    frames: list[str] = field(default_factory=list)
    scripts: list[str] = field(default_factory=list)                # scripts externos
    data_urls: list[str] = field(default_factory=list)              # direcciones citadas dentro del JavaScript
    actions: list[str] = field(default_factory=list)                # onclick, onchange y data-url de la página

    @property
    def best_table(self) -> Table | None:
        best = max(self.tables, key=lambda t: t.rings, default=None)
        return best if best and best.rings >= MIN_RINGS else None


def _join(url, href):
    try:
        return urldefrag(urljoin(url, href))[0]
    except ValueError:  # dirección mal escrita en la página
        return ""


def _clean(text, limit=80):
    return re.sub(r"\s+", " ", text or "").strip()[:limit]


class _Page(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.title, self.links, self.selects, self.forms = "", [], [], []
        self.frames, self.scripts, self.inline, self.actions = [], [], [], []
        self._text = None      # texto del <a>, <option>, <title> o <script> abierto
        self._link = None
        self._form = None
        self._select = None
        self._option = None
        self._in = None

    def _absolute(self, href):
        href = (href or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
            return ""
        return _join(self.url, href)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for name in _SCRIPT_ATTRS:
            if a.get(name):
                self.actions.append(f"<{tag} {name}> {_clean(a[name], 160)}")
        if tag == "a":
            self._link, self._text, self._in = self._absolute(a.get("href")), [], "a"
        elif tag == "title":
            self._text, self._in = [], "title"
        elif tag in ("iframe", "frame"):
            src = self._absolute(a.get("src"))
            if src:
                self.frames.append(src)
        elif tag == "script":
            if a.get("src"):
                self.scripts.append(self._absolute(a["src"]))
            else:
                self._text, self._in = [], "script"
        elif tag == "form":
            self._form = {"action": self._absolute(a.get("action")) or self.url,
                          "method": (a.get("method") or "get").upper(), "fields": [], "hidden": {}, "selects": []}
            self.forms.append(self._form)
        elif tag in ("input", "textarea", "button") and a.get("name"):
            if self._form is not None and a.get("type") != "password":
                value = ""
                if a.get("type") == "hidden":
                    self._form["hidden"][a["name"]] = a.get("value") or ""
                    value = f"={_clean(a['value'], 40)}" if a.get("value") else ""
                self._form["fields"].append(a["name"] + value)
        elif tag == "select":
            self._select = {"name": a.get("name") or a.get("id") or "", "options": [],
                            "form": self._form["action"] if self._form else ""}
            self.selects.append(self._select)
            if self._form is not None and a.get("name"):
                self._form["fields"].append(a["name"])
                self._form["selects"].append(a["name"])
        elif tag == "option" and self._select is not None:
            self._close_option()
            self._option, self._text, self._in = a.get("value"), [], "option"

    def _close_option(self):
        # Muchas webs no cierran <option>: se da por cerrada al abrir la siguiente o al cerrar el <select>.
        if self._in != "option":
            return
        label = _clean("".join(self._text), 60)
        self._select["options"].append((label if self._option is None else self._option, label))
        self._text, self._in = None, None

    def handle_endtag(self, tag):
        if tag in ("option", "select"):
            self._close_option()
            if tag == "select":
                self._select = None
            return
        if tag == "form":
            self._form = None
            return
        if tag != self._in:
            return
        text = "".join(self._text)
        if tag == "a" and self._link:
            self.links.append((self._link, _clean(text)))
        elif tag == "title":
            self.title = _clean(text, 120)
        elif tag == "script":
            self.inline.append(text)
        self._text, self._in, self._link = None, None, None

    def handle_data(self, data):
        if self._text is not None:
            self._text.append(data)


def _unique(items):
    return list(dict.fromkeys(i for i in items if i))


def looks_like_results(url: str, text: str = "") -> bool:
    haystack = f"{url} {text}".casefold()
    return any(word in haystack for word in RESULT_WORDS)


def _same_site(url, base_url):
    try:
        return same_site(url, base_url)
    except Blocked:
        return False


def _table(index, rows, sample_rows):
    columns, header_rows = detect_columns(rows)
    ring = columns.get("ring")
    body = rows[header_rows:]
    rings = sum(1 for r in body if ring is not None and ring < len(r) and normalize_ring(r[ring]).ok)
    return Table(index=index, rows=len(body), width=max(len(r) for r in rows),
                 header=[_clean(c, 30) for c in rows[0]] if header_rows else [], columns=columns, rings=rings,
                 sample=[[_clean(c, 30) for c in r] for r in body[:sample_rows]])


def outline(text: str, url: str, base_url: str, sample_rows: int = 3) -> Outline:
    page = _Page(url)
    page.feed(text)
    page.close()

    links, seen, others = [], set(), 0
    for href, label in page.links:
        if href in seen or href == url:
            continue
        seen.add(href)
        if _same_site(href, base_url):
            links.append((href, label))
        else:
            others += 1
    # Primero los que parecen de resultados o llevan parámetros (?race=12): son los que hay que seguir.
    links.sort(key=lambda item: (not looks_like_results(*item), not urlsplit(item[0]).query))

    data_urls = []
    for script in page.inline:
        data_urls += [_join(url, found) for found in _DATA_URL.findall(script)]

    return Outline(
        title=page.title,
        tables=[_table(i, rows, sample_rows) for i, rows in enumerate(html_tables(text))],
        links=links,
        other_sites=others,
        selects=[s for s in page.selects if s["options"]],
        forms=[f for f in page.forms if f["fields"]],
        frames=_unique(page.frames),
        scripts=_unique(page.scripts),
        data_urls=_unique(data_urls),
        actions=_unique(page.actions),
    )


def choice_url(found: Outline, name: str, value: str) -> str:
    """Dirección que abre el navegador al elegir `value` en el desplegable `name` (con sus campos ocultos)."""
    form = next((f for f in found.forms if name in f["selects"]), None)
    if form is None:
        names = ", ".join(n for f in found.forms for n in f["selects"]) or "ninguno"
        raise ValueError(f"No hay un desplegable «{name}» dentro de un formulario. Desplegables: {names}.")
    if form["method"] != "GET":
        raise ValueError(f"El formulario de «{name}» se envía por {form['method']}; solo se admiten los de tipo GET.")
    options = next((s["options"] for s in found.selects if s["name"] == name and s["form"] == form["action"]), [])
    if value not in [v for v, _ in options]:
        valid = ", ".join(f"{v} ({label})" for v, label in options[:30])
        raise ValueError(f"«{value}» no es una opción de «{name}». Opciones: {valid}.")
    parts = urlsplit(form["action"])
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k not in form["hidden"] and k != name]
    query += [*form["hidden"].items(), (name, value)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


def verdict(found: Outline) -> str:
    best = found.best_table
    if best:
        missing = [label for name, label in (("rank", "puesto"), ("loft", "palomar")) if name not in best.columns]
        extra = f" No se detectó la columna de {' ni la de '.join(missing)}: habrá que indicarla." if missing else ""
        return (f"IMPORTABLE: la tabla {best.index} tiene {best.rings} anillas válidas en {best.rows} filas. "
                f"Se puede cargar con importar_resultados.{extra}")
    hints = []
    if found.frames:
        hints.append("los resultados pueden estar dentro de un marco (iframe)")
    if found.data_urls or found.actions:
        hints.append("la página pide los datos con JavaScript")
    if found.selects:
        hints.append("hay que elegir temporada o carrera en un desplegable")
    if any(looks_like_results(*link) for link in found.links):
        hints.append("hay enlaces a otras páginas de resultados")
    reason = "; ".join(hints) if hints else "no se ve de dónde salen los datos"
    return f"NO IMPORTABLE TODAVÍA: ninguna tabla del HTML trae anillas. Pistas: {reason}."
