from django.core.management.base import BaseCommand

from directory import outreach
from directory.models import OutreachEmail


class Command(BaseCommand):
    help = ("Encola los correos a organizadores del directorio: el aviso de ficha publicada, las invitaciones a subir "
            "resultados y a pedir los pedigríes de los participantes, y el recordatorio anual. "
            "Lo ejecuta un temporizador cada día. Con los correos desactivados en el panel no envía nada.")

    def add_arguments(self, parser):
        parser.add_argument("--max", type=int, default=None, help="Correos como mucho en esta ejecución.")

    def handle(self, *args, **options):
        if not OutreachEmail.objects.filter(active=True).exists():
            self.stdout.write("Correos a organizadores desactivados: no se envía nada.")
            return
        sent = outreach.run(limit=options["max"])
        self.stdout.write(f"Bienvenidas: {sent[OutreachEmail.Key.LISTED]}; "
                          f"invitaciones a subir resultados: {sent[OutreachEmail.Key.RESULTS]}; "
                          f"invitaciones a pedir los pedigríes: {sent[OutreachEmail.Key.PEDIGREES]}; "
                          f"recordatorios anuales: {sent[OutreachEmail.Key.YEARLY]}.")
