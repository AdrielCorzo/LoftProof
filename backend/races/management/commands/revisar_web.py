"""Primera revisión de una web de resultados que todavía no es una fuente.

  loftproof revisar_web https://www.ejemplo.com/results
  loftproof revisar_web https://www.ejemplo.com/results --enlaces 40

Dice si su robots.txt deja leer la página a LoftProofBot y cuánto hay que esperar entre visitas, lee esa
página (una sola) y enseña los enlaces a términos, privacidad y reglamento para revisarlos a mano, las
tablas con anillas y los enlaces que parecen de resultados. No guarda nada y no da de alta la fuente:
eso se hace después en races/sources.py, con la nota del permiso, si los términos no lo prohíben.
"""
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from races import fetch
from races.outline import looks_like_results, outline, verdict

POLICY_WORDS = re.compile(
    r"terms|conditions|condiciones|t[eé]rminos|legal|privacy|privacidad|cookies|disclaimer|aviso|rules|regulation|"
    r"reglamento|regulamento|normas|voorwaarden|reglement|copyright|imprint|impressum",
    re.I,
)


class Command(BaseCommand):
    help = "Revisa robots.txt y una página de una web de resultados antes de darla de alta. No guarda nada."

    def add_arguments(self, parser):
        parser.add_argument("url", help="Página de la web (mejor la de resultados).")
        parser.add_argument("--enlaces", type=int, default=20, help="Máximo de enlaces de resultados que se listan.")

    def handle(self, *args, **o):
        url = o["url"].strip()
        try:
            host = urlsplit(url).hostname
        except ValueError:
            host = None
        if not host:
            raise CommandError("La dirección no es válida. Escríbela completa, con https://")
        base = f"{urlsplit(url).scheme}://{host}"
        out = self.stdout.write
        try:
            robots = fetch._robots(url, base, fresh=True)
        except fetch.FetchError as exc:
            raise CommandError(f"No se pudo leer el robots.txt: {exc}")
        agent = settings.SCRAPER_USER_AGENT.split("/")[0]
        allowed = robots.can_fetch(agent, url)
        delay = fetch.asked_delay(robots)
        out(f"{host}")
        out(f"robots.txt: {'PERMITE' if allowed else 'NO PERMITE'} leer {url}"
            + (f" · pide esperar {delay:g} s entre visitas" if delay else ""))
        if not allowed:
            out(self.style.WARNING("No se lee la página: esta web no se puede importar sin un acuerdo con su titular."))
            return
        try:
            text = fetch.fetch(url, base)
        except fetch.FetchError as exc:
            raise CommandError(str(exc))
        found = outline(text, url, base)
        out(f"Página: {found.title or '(sin título)'} · {len(text)} caracteres")
        out(self.style.SUCCESS(verdict(found)) if found.best_table else self.style.WARNING(verdict(found)))

        policies = [(href, label) for href, label in found.links if POLICY_WORDS.search(f"{href} {label}")]
        out(f"\nTÉRMINOS, PRIVACIDAD Y REGLAMENTO ({len(policies)}) — hay que leerlos antes de darla de alta")
        for href, label in policies[:15]:
            out(f"  {href}  [{label}]")
        if not policies:
            out("  No se ven enlaces a términos. Busca en el pie de página o pregunta al organizador.")

        results = [(href, label) for href, label in found.links if looks_like_results(href, label)]
        limit = max(o["enlaces"], 0)
        out(f"\nENLACES QUE PARECEN DE RESULTADOS ({len(results)})")
        for href, label in results[:limit]:
            out(f"  {href}  [{label}]")
        if found.selects:
            out(f"\nDESPLEGABLES: {', '.join(s['name'] or '(sin nombre)' for s in found.selects)}")
        if found.frames or found.data_urls:
            out("\nOJO: parte de la página se carga aparte (iframe o JavaScript):")
            for item in [*found.frames, *found.data_urls][:10]:
                out(f"  {item}")
