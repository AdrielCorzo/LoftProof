"""Resultados que sube el organizador de una ficha: leer el archivo (Excel o CSV), guardarlo para revisión e
importarlo cuando el equipo lo aprueba. Mientras no se importa, no cuenta para ninguna puntuación."""
import csv
import io
import re
import zipfile
from datetime import timedelta
from xml.etree import ElementTree

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from ledger.services import append
from notify import emails
from notify.services import notify
from races import duplicates, lost
from races.ingest import import_rows, recalc_scores
from races.models import Race
from races.parse import HEADERS, _key, to_rows

from .models import Listing, ListingRace, ResultsUpload
from .services import DirectoryError

EXTENSIONS = (".xlsx", ".csv", ".txt")
MAX_ROWS = 30000
MAX_UNZIPPED = 60 * 1024 * 1024
HEADER_SEARCH = 15  # filas de título que puede llevar el archivo antes de la cabecera
SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class UnreadableFile(Exception):
    """El archivo no es una hoja de Excel o un CSV que se pueda leer."""


def extension_of(filename):
    match = re.search(r"\.[A-Za-z0-9]{2,5}$", filename or "")
    return match.group(0).lower() if match else ""


def _column(reference):
    """«C12» → 2 (la columna, empezando en 0)."""
    index = 0
    for char in reference:
        if not char.isalpha():
            break
        index = index * 26 + (ord(char.upper()) - 64)
    return max(index - 1, 0)


def _xlsx_table(data):
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UnreadableFile from exc
    with archive:
        if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED:
            raise UnreadableFile
        names = archive.namelist()

        def xml(name):
            raw = archive.read(name)
            if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:  # una hoja de Excel nunca los lleva
                raise UnreadableFile
            try:
                return ElementTree.fromstring(raw)
            except ElementTree.ParseError as exc:
                raise UnreadableFile from exc

        shared = []
        if "xl/sharedStrings.xml" in names:
            for item in xml("xl/sharedStrings.xml").iter(SHEET + "si"):
                shared.append("".join(text.text or "" for text in item.iter(SHEET + "t")))
        sheets = sorted(n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
        if not sheets:
            raise UnreadableFile
        table = []
        for row in xml(sheets[0]).iter(SHEET + "row"):
            cells = {}
            for cell in row.iter(SHEET + "c"):
                value = cell.find(SHEET + "v")
                kind = cell.get("t")
                if kind == "s":
                    try:
                        text = shared[int(value.text)] if value is not None else ""
                    except (ValueError, IndexError, TypeError):
                        text = ""
                elif kind == "inlineStr":
                    text = "".join(t.text or "" for t in cell.iter(SHEET + "t"))
                else:
                    text = (value.text or "") if value is not None else ""
                    if re.fullmatch(r"-?\d+\.0+", text):  # Excel guarda 12 como 12.0
                        text = text.split(".")[0]
                cells[_column(cell.get("r", ""))] = text.strip()
            if cells and max(cells) < 200:
                table.append([cells.get(i, "") for i in range(max(cells) + 1)])
            if len(table) > MAX_ROWS:
                break
        return table


def _csv_table(data):
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise UnreadableFile
    if "\x00" in text:
        raise UnreadableFile
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    table = []
    for row in csv.reader(io.StringIO(text), dialect):
        if any(cell.strip() for cell in row):
            table.append(row)
        if len(table) > MAX_ROWS:
            break
    return table


def read_rows(data, filename):
    """Las filas con anilla del archivo (races.parse.Row). La cabecera puede no ser la primera fila."""
    extension = extension_of(filename)
    if extension not in EXTENSIONS:
        raise UnreadableFile
    table = _xlsx_table(data) if extension == ".xlsx" else _csv_table(data)
    for start in range(min(HEADER_SEARCH, len(table))):  # la fila que nombra la columna de la anilla
        if any(_key(cell) in HEADERS["ring"] for cell in table[start]):
            return to_rows(table[start:])
    return []


def uploads_today(listing):
    since = timezone.now() - timedelta(days=1)
    return listing.results_uploads.filter(created_at__gte=since).count()


def save_upload(listing, user, *, race_name, race_date, tier, distance_km, birds_sent, data, filename, rows,
                release_point="", temperature_c=None, conditions=""):
    """Guarda el archivo para revisión y avisa al organizador de que llegó. La distancia, el punto de suelta, la
    fecha y lo demás los declara el organizador: son responsabilidad suya."""
    upload = ResultsUpload(listing=listing, uploaded_by=user, race_name=race_name, race_date=race_date, tier=tier,
                           distance_km=distance_km, birds_sent=birds_sent, original_name=filename[:200],
                           extension=extension_of(filename), rows=rows, release_point=release_point[:120],
                           temperature_c=temperature_c, conditions=conditions[:300])
    upload.file.save("resultados", ContentFile(data), save=False)
    upload.save()
    append(action="directory.results.upload", actor=user, object_type=upload._meta.label, object_id=str(upload.pk),
           summary=f"«{listing.name}» subió los resultados de {race_name} ({race_date:%Y-%m-%d}): {rows} filas")
    notify(user, lambda: emails.results_received(race_name, rows), url=_edit_url(listing), email=True,
           button=emails.BUTTON_LISTING)
    return upload


def _edit_url(listing):
    from django.urls import reverse

    return reverse("web:listing_edit", args=[listing.slug])


def import_upload(upload, by=None):
    """Convierte el archivo en una carrera con sus resultados. Solo lo hace el equipo, después de revisarlo."""
    if upload.status != ResultsUpload.Status.RECEIVED:
        raise DirectoryError("Estos resultados ya se revisaron.")
    listing = upload.listing
    if listing.status == Listing.Status.REMOVED:
        raise DirectoryError("La ficha se eliminó.")
    if float(upload.distance_km) < settings.RACE_MIN_DISTANCE_KM:
        raise DirectoryError("La carrera es más corta que la distancia mínima: no se importa.")
    with upload.file.open("rb") as handle:
        data = handle.read()
    try:
        rows = read_rows(data, upload.original_name)
    except UnreadableFile:
        rows = []
    if not rows:
        raise DirectoryError("El archivo no tiene filas con anilla.")
    if Race.objects.filter(date=upload.race_date, organizer__iexact=listing.name[:160]).exists():
        raise DirectoryError("Ya hay una carrera de este organizador ese día: comprueba que no esté repetida.")
    with transaction.atomic():
        race = Race.objects.create(
            name=f"{listing.name} · {upload.race_name}"[:200], date=upload.race_date, country=listing.country,
            tier=upload.tier, field_size=max(upload.birds_sent, len(rows), 1), distance_km=upload.distance_km,
            permission=Race.Permission.ORGANIZER, source_status=Race.SourceStatus.IMPORTED,
            organizer=listing.name[:160])
        stats, touched = import_rows(race, rows)
        original = duplicates.check(race)
        inferred = [] if original else lost.infer_lost(race)
        ListingRace.objects.get_or_create(race=race, defaults={"listing": listing,
                                                               "source": ListingRace.Source.UPLOAD})
        upload.status, upload.race = ResultsUpload.Status.IMPORTED, race
        upload.reviewed_by, upload.reviewed_at = by, timezone.now()
        upload.save(update_fields=["status", "race", "reviewed_by", "reviewed_at"])
        if not listing.partner:
            listing.partner = True
            listing.save(update_fields=["partner", "partner_since", "updated_at"])
        append(action="directory.results.import", actor=by, object_type=race._meta.label, object_id=str(race.pk),
               summary=f"Resultados del organizador importados: {race.name} ({race.date:%Y-%m-%d}), "
                       f"{stats['results']} resultados, {stats['new_pigeons']} palomas nuevas sin reclamar",
               data={"upload": upload.pk, "duplicate_of": original.pk if original else None})
    affected = list(dict.fromkeys([*touched, *inferred]))
    recalc_scores(affected)
    from pigeons.pairs import refresh_pairs_of

    refresh_pairs_of(affected)
    if upload.uploaded_by_id:
        notify(upload.uploaded_by, lambda: emails.results_imported(upload.race_name, stats["results"]),
               url=_edit_url(listing), email=True, button=emails.BUTTON_LISTING)
    return race, stats


def reject_upload(upload, reason, by=None):
    if upload.status != ResultsUpload.Status.RECEIVED:
        raise DirectoryError("Estos resultados ya se revisaron.")
    reason = " ".join((reason or "").split())[:300] or "El archivo no se pudo comprobar."
    upload.status, upload.note = ResultsUpload.Status.REJECTED, reason
    upload.reviewed_by, upload.reviewed_at = by, timezone.now()
    upload.save(update_fields=["status", "note", "reviewed_by", "reviewed_at"])
    append(action="directory.results.reject", actor=by, object_type=upload._meta.label, object_id=str(upload.pk),
           summary=f"Resultados rechazados: {upload}: {reason}")
    if upload.uploaded_by_id:
        notify(upload.uploaded_by, lambda: emails.results_rejected(upload.race_name, reason),
               url=_edit_url(upload.listing), email=True, button=emails.BUTTON_LISTING)
    return upload
