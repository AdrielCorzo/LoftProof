from django.core.management.base import BaseCommand

from pigeons.models import Pigeon
from pigeons.scoring import update_score


class Command(BaseCommand):
    help = "Recalcula la puntuación familiar de todas las palomas (o de las anillas indicadas)."

    def add_arguments(self, parser):
        parser.add_argument("anillas", nargs="*", help="Anillas concretas; si no se indica ninguna, todas.")

    def handle(self, *args, **options):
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
