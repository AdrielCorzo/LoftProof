"""Borra las búsquedas guardadas de las cuentas que ya pasaron el plazo (SEARCH_LOG_DAYS).
Se ejecuta sola cada día (deploy.sh la añade al temporizador diario)."""
from django.core.management.base import BaseCommand

from accounts.activity import purge_searches


class Command(BaseCommand):
    help = "Borra las búsquedas guardadas más antiguas que SEARCH_LOG_DAYS."

    def handle(self, *args, **options):
        self.stdout.write(f"{purge_searches()} búsquedas antiguas borradas.")
