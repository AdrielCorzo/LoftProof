"""Datos de la portada del panel: pendientes y cifras. Consultas baratas aunque haya millones de filas."""
from datetime import timedelta

from django.db import connection
from django.db.models import Sum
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
        todo.append({"n": n, "label": "Disputas abiertas", "hint": "Vínculos que chocan con el registro",
                     "url": _url("pedigrees_dispute_changelist", "?status__exact=open"), "alert": n > 0})
        n = Dispute.objects.filter(status=Dispute.Status.OPEN, escalated_at__isnull=False).count()
        todo.insert(0, {"n": n, "label": "Casos que piden tu revisión", "hint": "Las partes no lo pudieron resolver",
                        "url": _url("pedigrees_dispute_changelist", "?status__exact=open&escalated_at__isempty=0"),
                        "alert": n > 0})
    if user.has_perm("accounts.view_user"):
        n = User.objects.filter(status=User.Status.REVIEW).count()
        todo.append({"n": n, "label": "Cuentas en revisión", "hint": "Detenidas por 3 pedigríes en conflicto",
                     "url": _url("accounts_user_changelist", "?status__exact=review"), "alert": n > 0})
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

    ledger = None
    if user.has_perm("ledger.view_ledgerentry"):
        last = LedgerEntry.objects.order_by("-id").only("id", "created_at", "summary", "redacted").first()
        ledger = {"last": last, "url": _url("ledger_ledgerentry_changelist"),
                  "verify_url": _url("ledger_ledgerentry_verify")}
    return {"todo": todo, "stats": stats, "ledger": ledger}
