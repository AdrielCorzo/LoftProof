"""Vuelve a leer los resultados de las carreras de los últimos días (RESULTS_UPDATE_DAYS, 5 por defecto).

Las webs corrigen los resultados en los días siguientes a la carrera (tiempos, descalificaciones, palomas
que llegan tarde). Cada día se vuelven a poner en cola las carreras importadas cuya fecha está dentro de ese
plazo; «procesar_importaciones» las lee y recalcula las puntuaciones. Pasado el plazo, quedan cerradas.

  python manage.py actualizar_recientes            # lo que hace el temporizador diario
  python manage.py actualizar_recientes --simular  # solo dice cuántas pondría en cola
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from races.models import ImportJob


class Command(BaseCommand):
    help = "Vuelve a poner en cola las carreras de los últimos días para actualizar sus resultados."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="No guarda nada.")

    def handle(self, *args, **o):
        today = timezone.localdate()
        since = today - timedelta(days=settings.RESULTS_UPDATE_DAYS)
        jobs = (ImportJob.objects.filter(status=ImportJob.Status.DONE, race__date__gte=since, race__date__lte=today)
                .exclude(race__isnull=True))
        latest = {}
        for job in jobs.order_by("created_at"):
            latest[job.url] = job.pk  # una vez por página de resultados
        if o["simular"]:
            self.stdout.write(f"Se volverían a leer {len(latest)} carreras (desde {since:%Y-%m-%d}).")
            return
        updated = ImportJob.objects.filter(pk__in=list(latest.values())).update(
            status=ImportJob.Status.QUEUED, error="", force=False)
        self.stdout.write(self.style.SUCCESS(f"Carreras en cola para actualizar: {updated}."))
