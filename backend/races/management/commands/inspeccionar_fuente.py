"""Enseña cómo está hecha una página de una fuente, antes de importarla.

  python manage.py inspeccionar_fuente --fuente 1
  python manage.py inspeccionar_fuente --fuente 1 --url "https://ejemplo.com/results.php?opt=1" --guardar
  python manage.py inspeccionar_fuente --fuente 1 --url … --elegir seasonId=15 --breve
  python manage.py inspeccionar_fuente --fuente 1 --url … --elegir seasonId=15 --abrir 2 --breve

Lee páginas públicas del dominio de la fuente, con permiso de su robots.txt, y lista sus tablas, enlaces,
desplegables, marcos y las direcciones que usa su JavaScript. No importa nada.

--elegir NOMBRE=VALOR  elige una opción de un desplegable (por ejemplo la temporada) como lo haría el
                       navegador y enseña la página que sale.
--abrir N              abre después el enlace número N de la lista y enseña esa página.
--breve                solo el veredicto, las tablas y los enlaces de resultados.
--guardar              deja una copia del HTML en MEDIA_ROOT/inspecciones/ para las pruebas del importador.
"""
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from races import fetch
from races.models import Race, ResultSource
from races.outline import choice_url, looks_like_results, outline, verdict


class Command(BaseCommand):
    help = "Muestra las tablas, enlaces y formularios de una página de una fuente activa. No importa nada."

    def add_arguments(self, parser):
        parser.add_argument("--fuente", type=int, required=True, help="Número (id) de la fuente en el panel.")
        parser.add_argument("--url", default="", help="Página que se quiere mirar (por defecto, la web de la fuente).")
        parser.add_argument("--elegir", default="", metavar="NOMBRE=VALOR", help="Opción de un desplegable.")
        parser.add_argument("--abrir", type=int, default=0, metavar="N", help="Abrir el enlace número N de la lista.")
        parser.add_argument("--filas", type=int, default=3, help="Filas de muestra por tabla.")
        parser.add_argument("--enlaces", type=int, default=40, help="Máximo de enlaces que se listan.")
        parser.add_argument("--breve", action="store_true", help="Solo veredicto, tablas y enlaces de resultados.")
        parser.add_argument("--guardar", action="store_true", help="Guardar una copia del HTML.")

    def handle(self, *args, **o):
        source = ResultSource.objects.filter(pk=o["fuente"]).first()
        if source is None:
            raise CommandError("No existe esa fuente.")
        if not source.enabled or source.permission == Race.Permission.NOT_ALLOWED:
            raise CommandError("La fuente está desactivada o no permite importar: primero hay que revisar su "
                               "robots.txt y sus términos.")
        rows = max(o["filas"], 0)
        url = o["url"] or source.base_url
        # Elegir una opción o abrir un enlace depende de la página anterior: comparten cookies.
        session = {"jar": fetch.new_session()} if o["elegir"] or o["abrir"] else {}

        def read(address):
            try:
                text = fetch.fetch(address, source.base_url, **session)
            except fetch.FetchError as exc:
                raise CommandError(str(exc))
            return text, outline(text, address, source.base_url, sample_rows=rows)

        text, found = read(url)
        if o["elegir"]:
            name, _, value = o["elegir"].partition("=")
            try:
                url = choice_url(found, name.strip(), value.strip())
            except ValueError as exc:
                raise CommandError(str(exc))
            text, found = read(url)
        if o["abrir"]:
            if not 1 <= o["abrir"] <= len(found.links):
                raise CommandError(f"No hay enlace número {o['abrir']}: la página tiene {len(found.links)}.")
            url = found.links[o["abrir"] - 1][0]
            text, found = read(url)

        out = self.stdout.write
        out(f"{source.name} · {url}")
        out(f"Título: {found.title or '(sin título)'} · {len(text)} caracteres")
        out(self.style.SUCCESS(verdict(found)) if found.best_table else self.style.WARNING(verdict(found)))

        out(f"\nTABLAS ({len(found.tables)})")
        for table in found.tables:
            columns = ", ".join(f"{name}={i}" for name, i in sorted(table.columns.items(), key=lambda c: c[1]))
            out(f"  [{table.index}] {table.rows} filas × {table.width} columnas · anillas válidas: {table.rings}"
                f" · columnas detectadas: {columns or 'ninguna'}")
            if table.header:
                out(f"      cabecera: {' | '.join(table.header)}")
            for row in table.sample:
                out(f"      {' | '.join(row)}")

        limit = max(o["enlaces"], 0)
        numbered = list(enumerate(found.links, start=1))
        if o["breve"]:
            numbered = [item for item in numbered if looks_like_results(*item[1])]
        out(f"\nENLACES DE LA MISMA WEB ({len(found.links)}; a otras webs: {found.other_sites})")
        for number, (href, label) in numbered[:limit]:
            mark = "*" if looks_like_results(href, label) else " "
            out(f"  {number:>3}{mark} {href}  [{label}]")
        if len(numbered) > limit:
            out(f"    … y {len(numbered) - limit} más (usa --enlaces)")

        if found.selects and not o["breve"]:
            out(f"\nDESPLEGABLES ({len(found.selects)})")
            for select in found.selects:
                where = f" → {select['form']}" if select["form"] else ""
                out(f"  {select['name'] or '(sin nombre)'}{where}")
                for value, label in select["options"][:30]:
                    out(f"      {value} = {label}")
        if found.forms and not o["breve"]:
            out(f"\nFORMULARIOS ({len(found.forms)})")
            for form in found.forms:
                out(f"  {form['method']} {form['action']} · campos: {', '.join(form['fields'])}")
        sections = [("MARCOS (iframe)", found.frames),
                    ("DIRECCIONES DENTRO DEL JAVASCRIPT", found.data_urls),
                    ("BOTONES Y ENLACES CON JAVASCRIPT", found.actions)]
        if not o["breve"]:
            sections.append(("SCRIPTS EXTERNOS", found.scripts))
        for title, items in sections:
            if items:
                out(f"\n{title} ({len(items)})")
                for item in items[:20]:
                    out(f"  {item}")

        if o["guardar"]:
            folder = Path(settings.MEDIA_ROOT) / "inspecciones" / urlsplit(source.base_url).hostname
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{timezone.localtime():%Y%m%d-%H%M%S}.html"
            path.write_text(text, encoding="utf-8")
            out(f"\nCopia guardada en {path}")
