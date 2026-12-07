"""Convertir una página o un CSV de resultados en filas (puesto, anilla, nombre, palomar).

Detecta solas las columnas por su cabecera en varios idiomas. Si no hay cabecera, busca la
columna donde casi todo son anillas y usa la primera columna numérica como puesto.
La configuración de la fuente puede fijar la tabla y las columnas a mano.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser

from pigeons.rings import normalize_ring


@dataclass
class Row:
    rank: int | None
    ring: str
    name: str = ""
    loft: str = ""


HEADERS = {
    "rank": ("pos", "position", "place", "plaats", "pl", "rank", "puesto", "lugar", "clas", "#", "nr", "no"),
    "ring": ("ring", "ringnr", "ringnummer", "ringno", "ringnumber", "anilla", "band", "bandno", "ring number"),
    "name": ("pigeonname", "birdname", "pigeon", "bird", "nombrepaloma", "paloma", "duif", "naamduif"),
    "loft": ("loft", "fancier", "owner", "liefhebber", "criador", "palomar", "team", "participant", "member",
             "propietario", "dueño", "dueno", "syndicate"),
}


def _key(text):
    text = "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z#]", "", text.casefold())


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._stack, self._cell = [], [], None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._stack.append([])
        elif tag == "tr" and self._stack:
            self._stack[-1].append([])
        elif tag in ("td", "th") and self._stack:
            if not self._stack[-1]:
                self._stack[-1].append([])
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._stack:
            self._stack[-1][-1].append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "table" and self._stack:
            table = [r for r in self._stack.pop() if any(c for c in r)]
            if table:
                self.tables.append(table)

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def html_tables(text: str) -> list[list[list[str]]]:
    parser = _Tables()
    parser.feed(text)
    parser.close()
    return parser.tables


def _rank(text):
    match = re.match(r"^\s*(\d{1,6})\b", str(text or ""))
    return int(match.group(1)) if match else None


def detect_columns(rows: list[list[str]]) -> tuple[dict, int]:
    """Devuelve ({campo: índice}, número de filas de cabecera)."""
    header = rows[0] if rows else []
    found = {}
    keys = [_key(c) for c in header]
    for field, words in HEADERS.items():
        for i, k in enumerate(keys):
            if i in found.values():
                continue
            if k in words or any(k.startswith(w) and len(w) >= 4 for w in words):
                found[field] = i
                break
    plain_name = next((i for i, k in enumerate(keys) if k in ("name", "nombre", "naam") and i not in found.values()), None)
    if plain_name is not None:
        found.setdefault("loft" if "loft" not in found else "name", plain_name)
    if "ring" in found:
        return found, 1

    # Sin cabecera reconocible: la columna con más anillas válidas.
    sample = rows[:60]
    width = max((len(r) for r in sample), default=0)
    best, best_hits = None, 0
    for i in range(width):
        hits = sum(1 for r in sample if i < len(r) and normalize_ring(r[i]).ok)
        if hits > best_hits:
            best, best_hits = i, hits
    if best is None or best_hits < max(2, len(sample) // 3):
        return {}, 0
    found = {"ring": best}
    for i in range(width):
        if i != best and sum(1 for r in sample if i < len(r) and _rank(r[i]) is not None) >= len(sample) * 0.6:
            found["rank"] = i
            break
    header_rows = 0 if normalize_ring(rows[0][best] if best < len(rows[0]) else "").ok else 1
    return found, header_rows


def to_rows(table: list[list[str]], columns: dict | None = None, skip: int | None = None) -> list[Row]:
    if columns:
        cols, header_rows = columns, (1 if skip is None else skip)
    else:
        cols, header_rows = detect_columns(table)
    if "ring" not in cols:
        return []

    def cell(row, field):
        i = cols.get(field)
        return row[i].strip() if i is not None and i < len(row) else ""

    out = []
    for position, row in enumerate(table[header_rows:], start=1):
        ring = cell(row, "ring")
        if not ring:
            continue
        rank = _rank(cell(row, "rank")) if "rank" in cols else position
        out.append(Row(rank=rank, ring=ring, name=cell(row, "name")[:120], loft=cell(row, "loft")[:120]))
    return out


_FIELD_SIZE = re.compile(
    r"(?:basketed|birds\s+entered|enjauladas|encestadas|ingekorfd|engaiolad[ao]s)\s*(?:birds)?\s*[:=]?\s*"
    r"(\d{1,3}(?:[.,]\d{3})+|\d{1,6})\b",
    re.I,
)


def field_size_hint(text: str) -> int | None:
    """Palomas enjauladas que dice la página de resultados («Basketed: 1728»), si lo dice."""
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or ""))
    match = _FIELD_SIZE.search(plain)
    if not match:
        return None
    number = int(re.sub(r"\D", "", match.group(1)))
    return number or None


def parse(text: str, adapter: str, config: dict | None = None) -> list[Row]:
    config = config or {}
    columns = config.get("columns") or None
    skip = config.get("skip")
    if adapter == "csv":
        sample = text[:4096]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        table = [r for r in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in r)]
        return to_rows(table, columns, skip)
    tables = html_tables(text)
    if "table" in config:
        index = int(config["table"])
        return to_rows(tables[index], columns, skip) if 0 <= index < len(tables) else []
    best: list[Row] = []
    for table in tables:
        rows = to_rows(table, columns, skip)
        if len(rows) > len(best):
            best = rows
    return best
