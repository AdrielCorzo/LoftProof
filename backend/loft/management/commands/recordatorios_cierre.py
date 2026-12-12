from django.core.management.base import BaseCommand

from loft import reminders
from notify.models import AutoEmail


class Command(BaseCommand):
    help = ("Encola el recordatorio del cierre de declaraciones a los palomeros: cada semana a quien no subió nada y "
            "solo el de una semana antes a quien ya subió algo. Lo ejecuta cada día un temporizador. Apagado en el "
            "panel, no envía nada.")

    def add_arguments(self, parser):
        parser.add_argument("--max", type=int, default=None, help="Correos como mucho en esta ejecución.")

    def handle(self, *args, **options):
        if not AutoEmail.is_active(AutoEmail.Key.DEADLINE):
            self.stdout.write("Recordatorio del cierre apagado: no se envía nada.")
            return
        self.stdout.write(f"Recordatorios del cierre en cola: {reminders.run(limit=options['max'])}.")
