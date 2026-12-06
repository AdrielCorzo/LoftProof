"""Carga la versión 1 de las tres políticas desde docs/legal (solo si todavía no existen)."""
import re
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from legal.models import PolicyVersion
from legal.services import publish

FILES = {
    PolicyVersion.Kind.TERMS: ("terminos.es.md", "terms.en.md"),
    PolicyVersion.Kind.PRIVACY: ("privacidad.es.md", "privacy.en.md"),
    PolicyVersion.Kind.SOURCES: ("fuentes-de-datos.es.md", "data-sources.en.md"),
}
EFFECTIVE = date(2026, 12, 6)


def read_markdown(path):
    """Devuelve (título, cuerpo): quita el «# Título» y la línea de versión del encabezado."""
    text = path.read_text(encoding="utf-8").strip()
    lines = text.splitlines()
    title = re.sub(r"^#\s*", "", lines[0]).strip()
    body_lines = lines[1:]
    while body_lines and (not body_lines[0].strip() or body_lines[0].lower().startswith(("versión", "version"))):
        body_lines.pop(0)
    return title, "\n".join(body_lines).strip()


class Command(BaseCommand):
    help = "Crea y publica la versión 1 de Términos, Privacidad y Fuentes de datos desde docs/legal."

    def handle(self, *args, **options):
        folder = settings.LEGAL_DOCS_DIR
        if not folder.is_dir():
            raise CommandError(f"No encuentro la carpeta de textos legales: {folder}")
        for kind, (es_file, en_file) in FILES.items():
            if PolicyVersion.objects.filter(kind=kind).exists():
                self.stdout.write(f"{kind}: ya existe, no se toca.")
                continue
            title_es, body_es = read_markdown(folder / es_file)
            title_en, body_en = read_markdown(folder / en_file)
            policy = PolicyVersion.objects.create(
                kind=kind, version=1, title_es=title_es, title_en=title_en, body_es=body_es, body_en=body_en,
                effective_date=EFFECTIVE, requires_acceptance=True,
            )
            publish(policy)
            missing = len(policy.placeholders())
            note = f" · {missing} datos entre corchetes por completar" if missing else ""
            self.stdout.write(self.style.SUCCESS(f"{kind}: versión 1 publicada{note}."))
