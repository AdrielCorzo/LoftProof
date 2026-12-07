"""Datos de la portada del panel: pendientes y cifras. Consultas baratas aunque haya millones de filas."""
from datetime import timedelta

from django.db import connection
from django.conf import settings
from django.db.models import Q, Sum
from django.urls import NoReverseMatch, reverse
from django.utils import timezone


def fast_count(model, threshold=100_000):
    """Estimación de PostgreSQL para tablas enormes; cuenta exacta para las pequeñas."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT reltuples::bigint FROM pg_class WHERE oid = %s::regclass", [model._meta.db_table])
        row = cursor.fetchone()
    if row and row[0] and row[0] > threshold:
        return int(row[0]), True
    return model.objects.count(), False


def backup_status(now=None):
    """Estado de la última copia de seguridad (lo escribe deploy/backup.sh). None si no aplica (desarrollo)."""
    import json
    from datetime import datetime
    from pathlib import Path

    now = now or timezone.now()
    path = Path(settings.BACKUP_STATUS_FILE)
    try:
        data = json.loads(path.read_text())
        finished = datetime.fromisoformat(data["finished_at"].replace("Z", "+00:00"))
    except FileNotFoundError:
        if settings.DEBUG:
            return None
        return {"n": "—", "label": "Copias de seguridad", "hint": "Todavía no hay ninguna: ejecuta deploy.sh",
                "url": "", "alert": True}
    except (OSError, ValueError, KeyError):
        return {"n": "?", "label": "Copias de seguridad", "hint": "No se puede leer el estado de la última copia",
                "url": "", "alert": True}
    hours = max(0, int((now - finished).total_seconds() // 3600))
    too_old = hours > settings.BACKUP_MAX_AGE_HOURS
    failed = data.get("status") != "ok"
    hint = data.get("message", "") if failed else ("Hace más de un día y medio sin copia" if too_old else
                                                   ("Fuera del servidor" if data.get("remote") else
                                                    "Solo en este servidor: activa también una copia externa"))
    return {"n": f"{hours} h", "label": "Última copia de seguridad", "hint": hint, "url": "",
            "alert": failed or too_old}


def _url(name, query=""):
    try:
        return reverse(f"admin:{name}") + query
    except NoReverseMatch:
        return ""


def dashboard(request):
    from accounts.models import User
    from ledger.models import LedgerEntry
    from pedigrees.models import Dispute, PedigreeUpload
    from pigeons.models import Pigeon
    from races.models import Race

    user = request.user
    now = timezone.now()
    todo, stats = [], []

    if user.has_perm("pedigrees.view_dispute"):
        n = Dispute.objects.filter(status=Dispute.Status.OPEN).count()
        todo.append({"n": n, "label": "Disputas abiertas", "hint": "Las resuelven los palomeros entre ellos",
                     "url": _url("pedigrees_dispute_changelist", "?status__exact=open"), "alert": False})
        due = Q(escalated_at__isnull=False) | Q(created_at__lte=now - timedelta(days=settings.DISPUTE_STAFF_AFTER_DAYS))
        n = Dispute.objects.filter(due, status=Dispute.Status.OPEN).count()
        todo.insert(0, {"n": n, "label": "Casos que te toca decidir", "hint": "Sin acuerdo entre las partes o más de 3 meses",
                        "url": _url("pedigrees_dispute_changelist", "?decide=lp"), "alert": n > 0})
    if user.has_perm("accounts.view_user"):
        n = User.objects.filter(status=User.Status.REVIEW).count()
        todo.append({"n": n, "label": "Cuentas en revisión", "hint": "Detenidas por 3 pedigríes en conflicto",
                     "url": _url("accounts_user_changelist", "?status__exact=review"), "alert": n > 0})
    if user.has_perm("loft.view_ownershipclaim"):
        from loft.models import OwnershipClaim

        n = OwnershipClaim.objects.filter(status=OwnershipClaim.Status.OPEN).count()
        todo.append({"n": n, "label": "Pedidos de dueño", "hint": "Palomas importadas a nombre de otro palomar",
                     "url": _url("loft_ownershipclaim_changelist", "?status__exact=open"), "alert": n > 0})
    if user.has_perm("races.view_importjob"):
        from races.models import ImportJob

        n = ImportJob.objects.filter(status__in=[ImportJob.Status.FAILED, ImportJob.Status.BLOCKED],
                                     created_at__gte=now - timedelta(days=7)).count()
        todo.append({"n": n, "label": "Importaciones con problemas (7 días)",
                     "hint": "Página sin tabla, web caída, sin permiso o robots.txt",
                     "url": _url("races_importjob_changelist", "?status__in=failed,blocked"), "alert": n > 0})
    if user.is_superuser:
        from loft.models import RecordUpload
        from pedigrees.models import PedigreeUpload as _Upload

        late = now - timedelta(minutes=5)
        n = (_Upload.objects.filter(status=_Upload.Status.QUEUED, created_at__lt=late).count()
             + RecordUpload.objects.filter(status=RecordUpload.Status.QUEUED, created_at__lt=late).count())
        if n:
            todo.insert(0, {"n": n, "label": "Fotos esperando a la IA (+5 min)",
                            "hint": "Revisa el servicio: systemctl status loftproof-reader", "url": "", "alert": True})
    if user.has_perm("pedigrees.view_pedigreeupload"):
        day = PedigreeUpload.objects.filter(created_at__gte=now - timedelta(days=1))
        todo.append({"n": day.count(), "label": "Pedigríes subidos (24 h)", "hint": "Incluye los que no se guardaron",
                     "url": _url("pedigrees_pedigreeupload_changelist"), "alert": False})
        month = PedigreeUpload.objects.filter(created_at__gte=now - timedelta(days=30), ai_used=True).aggregate(
            i=Sum("ai_input_tokens"), o=Sum("ai_output_tokens"), )
        reads = PedigreeUpload.objects.filter(created_at__gte=now - timedelta(days=30), ai_used=True).count()
        stats.append({"n": reads, "label": "Lecturas con IA (30 días)",
                      "hint": f"{(month['i'] or 0):,} tokens de entrada · {(month['o'] or 0):,} de salida".replace(",", ".")})

    for model, perm, label, url in (
        (Pigeon, "pigeons.view_pigeon", "Palomas", "pigeons_pigeon_changelist"),
        (Race, "races.view_race", "Carreras", "races_race_changelist"),
        (User, "accounts.view_user", "Cuentas", "accounts_user_changelist"),
    ):
        if user.has_perm(perm):
            n, estimated = fast_count(model)
            stats.append({"n": n, "label": label, "hint": "aproximado" if estimated else "", "url": _url(url)})

    if user.has_perm("notify.view_emailjob"):
        from notify.models import EmailJob

        waiting = EmailJob.objects.filter(sent_at__isnull=True).count()
        hint = "Se envían solos cada minuto" if settings.EMAIL_CONFIGURED else "Falta configurar el correo saliente"
        todo.append({"n": waiting, "label": "Correos en cola", "hint": hint,
                     "url": _url("notify_emailjob_changelist", "?sent_at__isempty=1"),
                     "alert": waiting > 0 and not settings.EMAIL_CONFIGURED})

    if user.is_superuser:
        backup = backup_status(now)
        if backup:
            todo.insert(0 if backup["alert"] else len(todo), backup)

    ledger = None
    if user.has_perm("ledger.view_ledgerentry"):
        last = LedgerEntry.objects.order_by("-id").only("id", "created_at", "summary", "redacted").first()
        ledger = {"last": last, "url": _url("ledger_ledgerentry_changelist"),
                  "verify_url": _url("ledger_ledgerentry_verify")}
    return {"todo": todo, "stats": stats, "ledger": ledger}
