"""Busca carreras nuevas en todas las fuentes activas y las pone en la cola de importación.

  python manage.py rastrear_activas                  # simulación: qué se pondría en cola (no guarda nada)
  python manage.py rastrear_activas --encolar        # lo que hace el temporizador diario
  python manage.py rastrear_activas --ultimas 3      # mirar las 3 temporadas más recientes en vez de 2

Solo recorre fuentes activas, con permiso y con configuración de rastreo («crawl»). Una fuente
desactivada o que no permite importar no se toca nunca. Por cada fuente mira solo las temporadas
más recientes (la actual y la anterior, que a veces aún cierra carreras); el histórico completo se
carga a mano con «rastrear_fuente --todas --encolar». Se respetan robots.txt, el Crawl-delay y la
pausa entre visitas (races/fetch.py). Lo que se importa lo procesa «procesar_importaciones».
Lo dudoso (? o !) no se importa: se avisa en el registro para que una persona lo revise.
"""
import re

from django.core.management.base import BaseCommand, CommandError

from races import crawl, fetch
from races.models import Race, ResultSource


def latest_seasons(options: list[tuple[str, str]], how_many: int) -> list[str]:
    """Valores de las temporadas más recientes del desplegable.

    Si los valores son números (ids que crecen con el tiempo), las de mayor número; si no, las últimas
    del desplegable.
    """
    values = [value for value, _ in options]
    if values and all(re.fullmatch(r"\d+", value) for value in values):
        return sorted(values, key=int, reverse=True)[:how_many]
    return values[-how_many:]


class Command(BaseCommand):
    help = "Busca carreras nuevas (temporadas recientes) en las fuentes activas y las pone en cola."

    def add_arguments(self, parser):
        parser.add_argument("--encolar", action="store_true", help="Poner en cola las carreras nuevas.")
        parser.add_argument("--ultimas", type=int, default=2, metavar="N",
                            help="Cuántas temporadas recientes mirar en cada fuente (por defecto 2).")

    def handle(self, *args, **o):
        if o["ultimas"] < 1:
            raise CommandError("--ultimas debe ser 1 o más.")
        out = self.stdout.write
        sources = [s for s in ResultSource.objects.filter(enabled=True).exclude(permission=Race.Permission.NOT_ALLOWED)
                   if (s.config or {}).get("crawl")]
        if not sources:
            out("No hay fuentes activas con rastreo configurado.")
            return
        failed, queued_total = [], 0
        for source in sources:
            try:
                found = crawl.seasons(source, jar=fetch.new_session())
                if not found:
                    raise ValueError("no se encontró el desplegable de temporadas")
                events = crawl.discover(source, latest_seasons(found, o["ultimas"]))
            except (ValueError, fetch.FetchError) as exc:
                failed.append(source.name)
                self.stderr.write(self.style.ERROR(f"{source.name}: {exc}"))
                continue
            new = [e for e in events if e.state == "new"]
            doubtful = [e for e in events if e.state in ("unknown", "no_date", "no_distance")]
            for event in doubtful:
                out(self.style.WARNING(f"{source.name}: revisar a mano · {event.name} ({event.detail}) {event.url}"))
            if o["encolar"] and new:
                queued_total += len(crawl.queue(source, new))
                out(self.style.SUCCESS(f"{source.name}: {len(new)} carreras nuevas puestas en cola."))
            else:
                out(f"{source.name}: {len(new)} carreras nuevas" + ("" if o["encolar"] else " (simulación, nada guardado)"))
        if failed:
            raise CommandError(f"Fallaron {len(failed)} fuentes: {', '.join(failed)}.")
        if o["encolar"]:
            out(f"Total en cola: {queued_total}.")
