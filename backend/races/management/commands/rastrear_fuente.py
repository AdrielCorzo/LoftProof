"""Busca las carreras de una fuente por temporadas y las pone en la cola de importación.

  python manage.py rastrear_fuente --fuente 1                     # lista las temporadas
  python manage.py rastrear_fuente --fuente 1 --temporada 15      # qué se importaría (no guarda nada)
  python manage.py rastrear_fuente --fuente 1 --todas --encolar   # todas las temporadas, a la cola
  python manage.py rastrear_fuente --fuente 1 --temporada 15 --reimportar   # repetir las ya importadas

Solo carreras de más de 100 millas (RACE_MIN_DISTANCE_KM): final, hot spots y las demás carreras. Los
entrenamientos y las carreras más cortas no se importan. Lo que no se sabe clasificar se enseña con «?»,
y lo que no tiene fecha o distancia legible con «!»: no se importa. Sin --encolar es una simulación. Las
páginas en cola las importa el temporizador (5 cada 5 minutos) o, en el momento,
«procesar_importaciones --max N».
"""
from django.core.management.base import BaseCommand, CommandError

from races import crawl, fetch
from races.models import Race, ResultSource

SYMBOLS = {"new": "+", "queued": "=", "imported": "=", "unknown": "?", "no_date": "!", "no_distance": "!"}
SKIPPED = ("training", "short")
STATES = {"queued": "ya en cola", "imported": "ya importada"}


class Command(BaseCommand):
    help = "Encuentra las carreras de más de 100 millas de una fuente por temporadas y las pone en cola."

    def add_arguments(self, parser):
        parser.add_argument("--fuente", type=int, required=True, help="Número (id) de la fuente en el panel.")
        parser.add_argument("--temporada", action="append", default=[], metavar="VALOR",
                            help="Valor de la temporada en el desplegable (se puede repetir).")
        parser.add_argument("--todas", action="store_true", help="Todas las temporadas.")
        parser.add_argument("--encolar", action="store_true", help="Poner en cola las carreras nuevas.")
        parser.add_argument("--reimportar", action="store_true",
                            help="Volver a poner en cola las carreras ya importadas de esas temporadas.")

    def handle(self, *args, **o):
        source = ResultSource.objects.filter(pk=o["fuente"]).first()
        if source is None:
            raise CommandError("No existe esa fuente.")
        if not source.enabled or source.permission == Race.Permission.NOT_ALLOWED:
            raise CommandError("La fuente está desactivada o no permite importar.")
        out = self.stdout.write
        try:
            crawl.settings_for(source)
            if not o["temporada"] and not o["todas"]:
                found = crawl.seasons(source, jar=fetch.new_session())
                if not found:
                    raise CommandError("No se encontró el desplegable de temporadas en la página.")
                out(f"{source.name}: temporadas disponibles (usa --temporada VALOR o --todas)")
                for value, label in found:
                    out(f"  {value:>4} = {label}")
                return
            events = crawl.discover(source, None if o["todas"] else o["temporada"])
        except (ValueError, fetch.FetchError) as exc:
            raise CommandError(str(exc))

        miles = crawl.min_distance_km() / crawl.KM_PER_MILE
        by_season: dict[str, list] = {}
        for event in events:
            by_season.setdefault(event.season, []).append(event)
        for season, items in by_season.items():
            counts = {state: sum(1 for e in items if e.state == state) for state in [*SYMBOLS, *SKIPPED]}
            out(f"\nTemporada {season}: {len(items)} eventos con resultados · {counts['new']} nuevas · "
                f"{counts['training']} entrenamientos y {counts['short']} de {miles:.0f} millas o menos "
                f"(no se importan)")
            for event in items:
                if event.state in SKIPPED:
                    continue
                day = event.day.isoformat() if event.day else "sin fecha  "
                tier = dict(Race.Tier.choices).get(event.tier, "") if event.tier else ""
                km = f"{event.distance_km.normalize():f}".replace(".", ",") + " km" if event.distance_km else "¿km?"
                note = event.detail or STATES.get(event.state, "")
                out(f"  {SYMBOLS[event.state]} {day}  {event.name}  [{tier or '—'} · {km}]"
                    f"{'  · ' + note if note else ''}")
                out(f"      {event.url}")

        if o["reimportar"]:
            count = crawl.requeue(events)
            out(self.style.SUCCESS(f"\n{count} carreras ya importadas vuelven a la cola. Se importan solas o ahora con: "
                                   f"procesar_importaciones --max {max(count, 1)}"))
        new = [e for e in events if e.state == "new"]
        doubtful = [e for e in events if e.state in ("unknown", "no_date")]
        out("")
        if doubtful:
            out(self.style.WARNING(f"{len(doubtful)} eventos marcados con ? o ! no se importan: revísalos."))
        if not new:
            out("No hay carreras nuevas para importar.")
        elif o["encolar"]:
            jobs = crawl.queue(source, new)
            out(self.style.SUCCESS(f"{len(jobs)} carreras puestas en cola. Se importan solas (5 cada 5 minutos) o "
                                   f"ahora con: procesar_importaciones --max {len(jobs)}"))
        else:
            out(f"Simulación: {len(new)} carreras se pondrían en cola. Nada se ha guardado. Añade --encolar.")
