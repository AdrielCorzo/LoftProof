"""Da de alta (o actualiza) las fuentes de resultados revisadas en races/sources.py.

  python manage.py cargar_fuentes            # comprueba robots.txt en vivo y activa solo las que lo permiten
  python manage.py cargar_fuentes --sin-red  # no consulta robots.txt (usa solo la revisión guardada)

Es seguro ejecutarlo varias veces. No importa resultados: para eso, importar_resultados (necesita
nombre, fecha, país y nº real de palomas de cada carrera).
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from races import fetch
from races.models import Race, ResultSource
from races.sources import SOURCES


class Command(BaseCommand):
    help = "Carga las fuentes de resultados revisadas, con la nota de permiso y la fecha."

    def add_arguments(self, parser):
        parser.add_argument("--sin-red", action="store_true", help="No consultar robots.txt ahora.")

    def handle(self, *args, **options):
        today = timezone.localdate().isoformat()
        for item in SOURCES:
            enabled, robots, extra = item["enable"], None, ""
            if not options["sin_red"]:
                try:
                    robots = fetch.robots_allows(item["check_url"], item["base_url"])
                    extra = f" Comprobado en vivo {today}: robots.txt {'permite' if robots else 'NO permite'} {item['check_url']}."
                except fetch.FetchError as exc:
                    extra = f" Comprobación en vivo {today} fallida: {exc}"
                    enabled = False
                if robots is False:
                    enabled = False
            existing = ResultSource.objects.filter(base_url=item["base_url"]).first()
            # La configuración de la lista se suma a la que ya tenga la fuente (lo cambiado en el panel se conserva).
            config = {**(existing.config if existing else {}), **item.get("config", {})}
            source, created = ResultSource.objects.update_or_create(
                base_url=item["base_url"],
                defaults={
                    "config": config,
                    "name": item["name"],
                    "permission": Race.Permission.ALLOWED if enabled else Race.Permission.NOT_ALLOWED,
                    "permission_note": item["note"] + extra,
                    "adapter": ResultSource.Adapter.HTML_TABLE,
                    "enabled": enabled,
                    "robots_allowed": robots,
                    "robots_checked_at": timezone.now() if robots is not None else None,
                },
            )
            state = "ACTIVA" if enabled else "desactivada"
            self.stdout.write(f"{'Creada' if created else 'Actualizada'} [{source.pk}] {source.name}: {state}.{extra}")
