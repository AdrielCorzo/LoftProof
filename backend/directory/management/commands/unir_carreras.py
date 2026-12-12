from django.core.management.base import BaseCommand

from directory import races


class Command(BaseCommand):
    help = ("Une a cada ficha publicada del directorio las carreras de su organizador (mismo nombre o misma página "
            "de resultados, en el mismo país). Lo ejecuta cada día el temporizador del directorio.")

    def handle(self, *args, **options):
        self.stdout.write(f"Carreras unidas a fichas: {races.link_all()}.")
