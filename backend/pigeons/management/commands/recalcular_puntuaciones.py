"""Recalcula la puntuación familiar.

- Sin argumentos: todas las palomas (lento con millones; solo para mantenimiento).
- Con anillas: solo esas.
- Con --pendientes: las palomas con datos (resultados, confianza o ajuste manual) que no se han
  recalculado desde el último cambio de parámetros o desde hace más de 7 días (los resultados pierden
  peso con el tiempo). Lo ejecuta un temporizador cada hora con --max 20000.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from pigeons.models import Pigeon, ScoringConfig
from pigeons.scoring import update_score
from races.models import Result


def pending_queryset(now=None):
    now = now or timezone.now()
    cutoff = now - timedelta(days=7)
    config = ScoringConfig.objects.filter(pk=1).first()
    if config and config.updated_at > cutoff:
        cutoff = config.updated_at
    has_data = (Q(score_confidence__gt=0) | ~Q(manual_adjust=0) | ~Q(score=50)
                | Q(Exists(Result.objects.filter(pigeon=OuterRef("pk")))))
    stale = Q(score_updated_at__isnull=True) | Q(score_updated_at__lt=cutoff)
    return Pigeon.objects.filter(has_data & stale).order_by("score_updated_at", "id")


class Command(BaseCommand):
    help = "Recalcula la puntuación familiar (todas, unas anillas o las pendientes por lotes)."

    def add_arguments(self, parser):
        parser.add_argument("anillas", nargs="*", help="Anillas concretas; si no se indica ninguna, todas.")
        parser.add_argument("--pendientes", action="store_true", help="Solo las que tocan (por lotes).")
        parser.add_argument("--max", type=int, default=20000, help="Máximo de palomas con --pendientes.")

    def handle(self, *args, **options):
        if options["pendientes"]:
            qs = pending_queryset()[: options["max"]]
        else:
            qs = Pigeon.objects.all()
            if options["anillas"]:
                qs = qs.filter(ring__in=[r.upper() for r in options["anillas"]])
        done = 0
        for pigeon in qs.only("id", "sire_id", "dam_id", "link_status").iterator(chunk_size=2000):
            update_score(pigeon)
            done += 1
            if done % 1000 == 0:
                self.stdout.write(f"{done} palomas…")
        self.stdout.write(self.style.SUCCESS(f"Puntuaciones recalculadas: {done}."))
