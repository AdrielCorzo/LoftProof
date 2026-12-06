"""Procesa la cola de importaciones de resultados. Lo ejecuta un temporizador cada 5 minutos."""
from django.conf import settings
from django.core.management.base import BaseCommand

from races.ingest import run_queue


class Command(BaseCommand):
    help = "Importa las páginas de resultados que están en cola (Carreras → Importaciones en el panel)."

    def add_arguments(self, parser):
        parser.add_argument("--max", type=int, default=settings.SCRAPER_JOBS_PER_RUN)

    def handle(self, *args, **options):
        for job in run_queue(options["max"]):
            line = f"{job.get_status_display()}: {job} — {job.error or job.stats}"
            self.stdout.write(self.style.SUCCESS(line) if job.status == "done" else self.style.WARNING(line))
