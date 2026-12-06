from django.core.management.base import BaseCommand

from notify.services import send_pending


class Command(BaseCommand):
    help = "Envía los correos en cola (lo ejecuta un temporizador cada minuto)."

    def handle(self, *args, **options):
        sent, failed = send_pending()
        if sent or failed:
            self.stdout.write(f"Correos enviados: {sent}; con error: {failed}.")
