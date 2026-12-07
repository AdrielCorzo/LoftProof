"""Guarda una copia fechada de las políticas (robots.txt, términos, privacidad) de cada fuente.

  python manage.py archivar_politicas              # todas las fuentes de races/sources.py
  python manage.py archivar_politicas --fuente 3   # solo una (id de la fuente en el panel)

Cada copia queda en MEDIA_ROOT/politicas_fuentes/<dominio>/<AAAA-MM-DD>/<nombre>.txt junto con su huella SHA-256
(índice.json). Sirve de prueba de lo que decía la web el día que la revisamos. Solo lee páginas públicas, con el
nombre LoftProofBot y respetando robots.txt (el propio robots.txt se descarga siempre, como lo hace cualquier robot).
"""
import hashlib
import json
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from races import fetch
from races.models import ResultSource
from races.sources import SOURCES


class Command(BaseCommand):
    help = "Archiva una copia fechada de las políticas de las fuentes de resultados."

    def add_arguments(self, parser):
        parser.add_argument("--fuente", type=int, default=None, help="Id de una fuente del panel.")

    def handle(self, *args, **options):
        from pathlib import Path

        wanted = None
        if options["fuente"]:
            source = ResultSource.objects.filter(pk=options["fuente"]).first()
            wanted = source.base_url.rstrip("/") if source else "__ninguna__"
        today = timezone.localdate().isoformat()
        for item in SOURCES:
            if wanted and item["base_url"].rstrip("/") != wanted:
                continue
            host = urlsplit(item["base_url"]).hostname
            folder = Path(settings.MEDIA_ROOT) / "politicas_fuentes" / host / today
            folder.mkdir(parents=True, exist_ok=True)
            index = {"fuente": item["name"], "fecha": today, "archivos": []}
            for kind, url in item.get("policy_urls", {}).items():
                try:
                    if kind != "robots" and not fetch.robots_allows(url, item["base_url"]):
                        raise fetch.Blocked("robots.txt no permite leer esta página.")
                    text = fetch._get(url, item["base_url"], settings.SCRAPER_MAX_MB * 1024 * 1024)
                except fetch.FetchError as exc:
                    self.stdout.write(self.style.WARNING(f"{host} {kind}: no se pudo archivar ({exc})"))
                    index["archivos"].append({"nombre": kind, "url": url, "error": str(exc)})
                    continue
                (folder / f"{kind}.txt").write_text(text, encoding="utf-8")
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                index["archivos"].append({"nombre": kind, "url": url, "sha256": digest, "bytes": len(text)})
                self.stdout.write(self.style.SUCCESS(f"{host} {kind}: guardado ({digest[:12]}…)"))
            (folder / "indice.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
