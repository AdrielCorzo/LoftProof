"""Lector en segundo plano: lee con IA las fotos en cola (pedigríes y registros del palomar).

Lo ejecuta el servicio loftproof-reader, que siempre está en marcha. Sin trabajo, espera 2 segundos.
Cada hora termina y systemd lo vuelve a arrancar (así no acumula memoria).
Con --una-vez procesa lo que haya en cola y termina (útil para probar).
"""
import logging
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections, connection, transaction

from loft.models import RecordUpload
from pedigrees.models import PedigreeUpload

logger = logging.getLogger("loftproof.reader")


def next_job():
    """La foto más antigua en cola, bloqueada para que otro lector no la coja a la vez."""
    pedigree = (PedigreeUpload.objects.select_for_update(skip_locked=True)
                .filter(status=PedigreeUpload.Status.QUEUED).order_by("created_at").first())
    record = (RecordUpload.objects.select_for_update(skip_locked=True)
              .filter(status=RecordUpload.Status.QUEUED).order_by("created_at").first())
    if pedigree and record:
        return pedigree if pedigree.created_at <= record.created_at else record
    return pedigree or record


def run_one() -> bool:
    from loft.processing import process as process_record
    from pedigrees.processing import process as process_pedigree

    with transaction.atomic():
        job = next_job()
        if job is None:
            return False
        try:
            outcome = process_pedigree(job) if isinstance(job, PedigreeUpload) else process_record(job)
            logger.info("lectura %s %s: %s", type(job).__name__, job.public_id, outcome)
        except Exception:  # una foto rota no puede parar la cola
            logger.exception("lectura %s %s falló", type(job).__name__, job.public_id)
            job.status = job.Status.READ
            job.ai_error = "error interno al leer"
            job.save(update_fields=["status", "ai_error"])
    return True


class Command(BaseCommand):
    help = "Lee con IA las fotos en cola (pedigríes y registros del palomar)."

    def add_arguments(self, parser):
        parser.add_argument("--una-vez", action="store_true", help="Procesa la cola y termina.")
        parser.add_argument("--minutos", type=int, default=60, help="Termina tras este tiempo (systemd lo reinicia).")

    def handle(self, *args, **options):
        deadline = time.monotonic() + options["minutos"] * 60
        done = 0
        while time.monotonic() < deadline:
            if not connection.in_atomic_block:  # (en las pruebas todo va dentro de una transacción)
                close_old_connections()
            if run_one():
                done += 1
                continue
            if options["una_vez"]:
                break
            time.sleep(2)
        self.stdout.write(f"Lecturas hechas: {done}.")
