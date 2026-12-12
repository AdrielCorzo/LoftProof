"""Sincroniza las políticas publicadas con los textos de docs/legal.

- Si una política no existe, crea y publica la versión 1 (exige aceptación).
- Si el texto de docs/legal cambió respecto a la versión vigente, publica una versión nueva: la siguiente,
  o la del encabezado («Versión 3 · …») si es mayor.
  Si docs/legal/cambio.json describe esa versión, usa su nota y, si dice «importante», pide a todos
  que la acepten de nuevo. Si no, es un cambio menor (o --importante para forzarlo).
- Si no cambió nada, no hace nada. Se ejecuta en cada despliegue.
"""
import json
import re

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from legal.models import PolicyVersion
from legal.services import publish

FILES = {
    PolicyVersion.Kind.TERMS: ("terminos.es.md", "terms.en.md"),
    PolicyVersion.Kind.PRIVACY: ("privacidad.es.md", "privacy.en.md"),
    PolicyVersion.Kind.SOURCES: ("fuentes-de-datos.es.md", "data-sources.en.md"),
    PolicyVersion.Kind.ORGANIZERS: ("normas-organizadores.es.md", "organizer-rules.en.md"),
}


def read_markdown(path):
    """Devuelve (título, cuerpo): quita el «# Título» y la línea de versión del encabezado."""
    text = path.read_text(encoding="utf-8").strip()
    lines = text.splitlines()
    title = re.sub(r"^#\s*", "", lines[0]).strip()
    body_lines = lines[1:]
    while body_lines and (not body_lines[0].strip() or body_lines[0].lower().startswith(("versión", "version"))):
        body_lines.pop(0)
    return title, "\n".join(body_lines).strip()


def header_version(path):
    """El número de «Versión 3 · fecha» del encabezado, o 0 si no lo tiene."""
    for line in path.read_text(encoding="utf-8").splitlines()[1:6]:
        match = re.match(r"^\s*versi[oó]n\s+(\d+)", line, flags=re.I)
        if match:
            return int(match.group(1))
    return 0


class Command(BaseCommand):
    help = "Publica las políticas de docs/legal: la versión 1 si no existen, o una versión nueva si el texto cambió."

    def add_arguments(self, parser):
        parser.add_argument("--importante", action="store_true",
                            help="Cambio importante: pedir a todos que acepten la versión nueva.")
        parser.add_argument("--nota-es", default="Texto revisado.", help="Qué cambió (español).")
        parser.add_argument("--nota-en", default="Text revised.", help="Qué cambió (inglés).")

    @staticmethod
    def planned_change(folder, kind, version):
        """La nota de docs/legal/cambio.json, si es para esta versión de esta política."""
        path = folder / "cambio.json"
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return None
        if data.get("versiones", {}).get(kind) != version:
            return None
        return bool(data.get("importante")), str(data.get("nota_es", ""))[:300], str(data.get("nota_en", ""))[:300]

    def handle(self, *args, **options):
        folder = settings.LEGAL_DOCS_DIR
        if not folder.is_dir():
            raise CommandError(f"No encuentro la carpeta de textos legales: {folder}")
        for kind, (es_file, en_file) in FILES.items():
            title_es, body_es = read_markdown(folder / es_file)
            title_en, body_en = read_markdown(folder / en_file)
            current = PolicyVersion.current(kind)
            if current is None:
                version, requires, note_es, note_en = 1, kind in PolicyVersion.GENERAL, "", ""
            elif (current.title_es, current.body_es, current.title_en, current.body_en) == (title_es, body_es, title_en, body_en):
                self.stdout.write(f"{kind}: sin cambios (versión {current.version}).")
                continue
            else:
                latest = PolicyVersion.objects.filter(kind=kind).order_by("-version").first()
                # El número del encabezado manda si es mayor: un servidor que se saltó una versión publica
                # directamente la del texto (y su nota de cambio.json), en vez de «versión 2» como cambio menor.
                version = max(latest.version + 1, header_version(folder / es_file))
                requires, note_es, note_en = options["importante"], options["nota_es"], options["nota_en"]
                planned = self.planned_change(folder, str(kind), version)
                if planned and not options["importante"]:
                    requires, note_es, note_en = planned
            policy = PolicyVersion.objects.create(
                kind=kind, version=version, title_es=title_es, title_en=title_en, body_es=body_es, body_en=body_en,
                change_note_es=note_es, change_note_en=note_en, effective_date=timezone.localdate(),
                requires_acceptance=requires,
            )
            publish(policy)
            missing = len(policy.placeholders())
            extra = f" · {missing} datos entre corchetes por completar" if missing else ""
            self.stdout.write(self.style.SUCCESS(f"{kind}: versión {version} publicada{extra}."))
