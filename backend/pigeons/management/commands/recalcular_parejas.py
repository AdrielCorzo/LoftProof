"""Recalcula el ranking de parejas reproductoras.

- Sin opciones: las parejas pendientes (un pariente tuvo un resultado, cambió un vínculo o cambiaron los
  parámetros) y las calculadas hace más de 7 días (los resultados pierden peso con el tiempo).
  Lo ejecuta un temporizador cada 10 minutos.
- --todas: busca todas las parejas declaradas en alguna región y las calcula (primera carga o reconstrucción).
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from pigeons.models import PairScore, ScoringConfig
from pigeons.pairs import discover_pairs, save_pair


def pending_pairs(now=None):
    now = now or timezone.now()
    cutoff = now - timedelta(days=7)
    config = ScoringConfig.objects.filter(pk=1).first()
    if config and config.updated_at > cutoff:
        cutoff = config.updated_at
    rows = (PairScore.objects.filter(year=0, age=PairScore.Age.ALL)
            .filter(Q(stale=True) | Q(updated_at__isnull=True) | Q(updated_at__lt=cutoff))
            .order_by("-stale", "updated_at").values_list("sire_id", "dam_id"))
    return list(dict.fromkeys(rows))  # una pareja declarada en dos regiones se calcula una vez


class Command(BaseCommand):
    help = "Recalcula el ranking de parejas reproductoras (pendientes o todas)."

    def add_arguments(self, parser):
        parser.add_argument("--todas", action="store_true", help="Buscar y calcular todas las parejas.")
        parser.add_argument("--primera-vez", action="store_true",
                            help="Como --todas, pero solo si el ranking todavía está vacío (lo usa deploy.sh).")
        parser.add_argument("--max", type=int, default=20000)

    def handle(self, *args, **options):
        if options["primera_vez"]:
            if PairScore.objects.exists():
                self.stdout.write("El ranking de parejas ya existe: nada que hacer.")
                return
            options["todas"] = True
        source = discover_pairs() if options["todas"] else pending_pairs()
        done = 0
        for sire_id, dam_id in source.iterator(chunk_size=2000) if hasattr(source, "iterator") else source:
            save_pair(sire_id, dam_id)
            done += 1
            if not options["todas"] and done >= options["max"]:
                break
            if done % 1000 == 0:
                self.stdout.write(f"{done} parejas…")
        self.stdout.write(self.style.SUCCESS(f"Parejas recalculadas: {done}."))
