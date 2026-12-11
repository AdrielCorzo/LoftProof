"""La actividad de una cuenta, para el panel: todo lo que hizo, en una sola lista por fecha.

No guarda nada nuevo salvo las búsquedas (SearchLog). Lo demás ya estaba registrado y aquí solo se junta:
- registro encadenado: palomas añadidas, parejas, pichones, pedigríes subidos, ediciones, disputas, alta…
- movimientos de créditos: compras, ajustes del administrador, consultas pagadas y pedigríes
- pedigríes descargados gratis (los de pago ya salen como movimiento de créditos)
- eventos de seguridad
"""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import SearchLog, SecurityEvent

PAGE = 100

GROUPS = (
    ("todo", "Todo"),
    ("palomas", "Palomas y palomar"),
    ("busquedas", "Búsquedas"),
    ("creditos", "Créditos"),
    ("cuenta", "Cuenta y seguridad"),
)

# Lo que dice cada acción del registro encadenado, en llano. Lo que no esté aquí sale con su código.
LEDGER_LABELS = {
    "user.signup": "Creó la cuenta",
    "user.activate": "Activó la cuenta",
    "policy.accept": "Aceptó las políticas",
    "loft.register": "Añadió una paloma",
    "loft.claim": "Pidió ser dueño de una paloma",
    "loft.claim_approved": "Petición de dueño aprobada",
    "loft.claim_rejected": "Petición de dueño rechazada",
    "loft.pair": "Creó una pareja",
    "loft.pair_removed": "Quitó una pareja",
    "loft.youngster": "Declaró un pichón",
    "loft.ring_series": "Añadió una serie de anillas",
    "loft.ring_series_removed": "Quitó una serie de anillas",
    "pigeon.edit": "Editó una paloma",
    "pedigree.upload": "Subió un pedigrí",
    "pedigree.attest": "Declaró un pedigrí como verdadero",
    "security.upload_block": "Subidas bloqueadas",
    "account.review": "Cuenta enviada a revisión",
    "admin.account_status": "El administrador cambió el estado",
    "admin.change": "El administrador modificó la cuenta",
    "admin.create": "El administrador creó la cuenta",
}
ACCOUNT_PREFIXES = ("user.", "policy.", "admin.", "account.", "security.")


def log_search(user, *, query="", filters="", selected="", source=SearchLog.Source.WEB):
    """Anota una búsqueda. No anota nada si no hay cuenta o si la búsqueda está vacía."""
    if not getattr(user, "is_authenticated", False):
        return None
    query, filters, selected = (query or "").strip(), (filters or "").strip(), (selected or "").strip()
    if not (query or filters or selected):
        return None
    return SearchLog.objects.create(user=user, query=query[:200], filters=filters[:300], selected=selected[:40],
                                    source=source)


def purge_searches(now=None) -> int:
    """Borra las búsquedas más antiguas que SEARCH_LOG_DAYS. Devuelve cuántas borró."""
    limit = (now or timezone.now()) - timedelta(days=settings.SEARCH_LOG_DAYS)
    deleted, _detail = SearchLog.objects.filter(created_at__lt=limit).delete()
    return deleted


def _row(at, group, what, detail="", by=""):
    return {"at": at, "group": group, "group_label": dict(GROUPS)[group], "what": what, "detail": detail, "by": by}


def _ledger_rows(user, before):
    from ledger.models import LedgerEntry

    def cut(qs):
        qs = qs.exclude(action__startswith="credits.")  # ya salen como movimientos de créditos
        if before:
            qs = qs.filter(created_at__lt=before)
        return list(qs.order_by("-created_at", "-id")[:PAGE])

    own = cut(LedgerEntry.objects.filter(actor=user))
    # Lo que otros (el administrador o el sistema) hicieron sobre esta cuenta.
    about = cut(LedgerEntry.objects.filter(object_type=user._meta.label, object_id=str(user.pk)).exclude(actor=user))
    rows = []
    for entry in own + about:
        group = "cuenta" if entry.action.startswith(ACCOUNT_PREFIXES) else "palomas"
        by = "" if entry.actor_id == user.pk else entry.actor_label
        rows.append(_row(entry.created_at, group, LEDGER_LABELS.get(entry.action, entry.action), entry.summary, by))
    return rows


def _credit_rows(user, before):
    from credits.models import CreditTransaction, PedigreeDownload

    qs = CreditTransaction.objects.filter(user=user).select_related("created_by")
    free = PedigreeDownload.objects.filter(user=user, charged=0).select_related("pigeon")
    if before:
        qs, free = qs.filter(created_at__lt=before), free.filter(created_at__lt=before)
    rows = []
    for tx in qs.order_by("-created_at", "-id")[:PAGE]:
        detail = f"{tx.amount:+d} créditos · saldo {tx.balance_after}"
        if tx.note:
            detail += f" · {tx.note}"
        rows.append(_row(tx.created_at, "creditos", tx.get_kind_display(), detail,
                         str(tx.created_by) if tx.created_by_id else ""))
    for download in free.order_by("-created_at")[:PAGE]:
        ring = download.pigeon.ring if download.pigeon_id else "paloma borrada"
        rows.append(_row(download.created_at, "creditos", "Descargó un pedigrí (gratis)", f"{ring} · {download.code}"))
    return rows


def _search_rows(user, before):
    qs = SearchLog.objects.filter(user=user)
    if before:
        qs = qs.filter(created_at__lt=before)
    rows = []
    for log in qs.order_by("-created_at", "-id")[:PAGE]:
        parts = []
        if log.query:
            parts.append(f"«{log.query}»")
        if log.filters:
            parts.append(log.filters)
        if log.selected:
            parts.append(f"abrió {log.selected}")
        what = "Buscó palomas" if (log.query or log.filters) else "Abrió una ficha en el buscador"
        if log.source == SearchLog.Source.API:
            what += " (app)"
        rows.append(_row(log.created_at, "busquedas", what, " · ".join(parts)))
    return rows


def _security_rows(user, before):
    qs = SecurityEvent.objects.filter(user=user)
    if before:
        qs = qs.filter(created_at__lt=before)
    return [_row(event.created_at, "cuenta", event.get_kind_display(), event.detail)
            for event in qs.order_by("-created_at")[:PAGE]]


SOURCES = {
    "palomas": (_ledger_rows,),
    "busquedas": (_search_rows,),
    "creditos": (_credit_rows,),
    "cuenta": (_ledger_rows, _security_rows),
}


def timeline(user, group="todo", before=None):
    """Devuelve (filas, siguiente): las PAGE acciones más recientes de la cuenta anteriores a `before`,
    y la fecha desde la que seguir (None si no hay más). Cada fuente aporta como mucho PAGE filas,
    así que la página sale completa y en orden aunque la cuenta tenga muchísima actividad."""
    if group not in dict(GROUPS):
        group = "todo"
    sources = (_ledger_rows, _credit_rows, _search_rows, _security_rows) if group == "todo" else SOURCES[group]
    rows = []
    for source in sources:
        rows += source(user, before)
    if group != "todo":
        rows = [row for row in rows if row["group"] == group]
    rows.sort(key=lambda row: row["at"], reverse=True)
    page = rows[:PAGE]
    following = page[-1]["at"] if len(rows) > PAGE else None
    return page, following


def summary(user):
    """Las cifras de la cabecera de la página de actividad."""
    from credits.models import CreditTransaction, PedigreeDownload
    from loft.models import LoftBird

    manual = CreditTransaction.objects.filter(user=user, kind=CreditTransaction.Kind.ADMIN, amount__gt=0)
    return [
        ("Saldo", f"{user.credits} créditos"),
        ("Créditos puestos a mano", sum(manual.values_list("amount", flat=True))),
        ("Palomas en su palomar", LoftBird.objects.filter(user=user).count()),
        ("Búsquedas guardadas", SearchLog.objects.filter(user=user).count()),
        ("Pedigríes descargados", PedigreeDownload.objects.filter(user=user).count()),
        ("Último acceso", timezone.localtime(user.last_login).strftime("%d/%m/%Y %H:%M") if user.last_login else "nunca"),
    ]
