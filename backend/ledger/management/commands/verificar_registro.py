from django.core.management.base import BaseCommand, CommandError

from ledger.services import verify_chain


class Command(BaseCommand):
    help = "Recalcula las huellas del registro encadenado y avisa si alguna entrada fue alterada."

    def handle(self, *args, **options):
        report = verify_chain()
        if report.ok:
            self.stdout.write(self.style.SUCCESS(f"Registro íntegro: {report.checked} entradas verificadas."))
            return
        raise CommandError(
            f"Registro alterado en la entrada #{report.first_bad_id} ({report.reason}). "
            f"Entradas correctas antes de esa: {report.checked}."
        )
