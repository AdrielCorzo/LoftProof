"""Importa una página de resultados ahora mismo (sin esperar al temporizador).

Ejemplo:
  python manage.py importar_resultados --fuente 3 --url https://ejemplo.com/final-2026.html \
      --carrera "Final Race 2026" --fecha 2026-09-12 --tipo final --pais ZA
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from races.ingest import run_job
from races.models import ImportJob, Race, ResultSource


class Command(BaseCommand):
    help = "Importa una página de resultados de una fuente activa y con permiso."

    def add_arguments(self, parser):
        parser.add_argument("--fuente", type=int, required=True, help="Número (id) de la fuente en el panel.")
        parser.add_argument("--url", required=True)
        parser.add_argument("--carrera", required=True)
        parser.add_argument("--fecha", required=True, help="AAAA-MM-DD")
        parser.add_argument("--tipo", default=Race.Tier.CLUB, choices=Race.Tier.values)
        parser.add_argument("--pais", required=True, help="Código de 2 letras")
        parser.add_argument("--palomas", type=int, default=None, help="Palomas en la carrera (por defecto, las filas)")

    def handle(self, *args, **o):
        source = ResultSource.objects.filter(pk=o["fuente"]).first()
        if source is None:
            raise CommandError("No existe esa fuente.")
        try:
            race_date = date.fromisoformat(o["fecha"])
        except ValueError:
            raise CommandError("La fecha tiene que ser AAAA-MM-DD.")
        job = ImportJob.objects.create(source=source, url=o["url"], race_name=o["carrera"], race_date=race_date,
                                       tier=o["tipo"], country=o["pais"], field_size=o["palomas"])
        job = run_job(job)
        self.stdout.write(f"{job.get_status_display()}: {job.error or job.stats}")
