"""Protecciones automáticas de las cuentas. Los números están en config/security.py.

- Fotos que no son pedigríes: 3 en 24 h bloquean las subidas 1 hora; a los 3 bloqueos,
  la cuenta pasa a revisión de un administrador.
- (La regla de los 3 pedigríes en conflicto está en pedigrees/services.py.)
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import SecurityEvent, User
from ledger.services import append


def upload_block_minutes_left(user) -> int:
    until = user.upload_blocked_until
    if until and until > timezone.now():
        return max(1, int((until - timezone.now()).total_seconds() // 60) + 1)
    return 0


def register_bad_image(user, detail="") -> str:
    """Anota una foto que no es un pedigrí. Devuelve 'ok', 'blocked' o 'review'."""
    from notify.services import notify

    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        SecurityEvent.objects.create(user=user, kind=SecurityEvent.Kind.BAD_IMAGE, detail=detail[:300])
        since = timezone.now() - timedelta(hours=24)
        last_block = (SecurityEvent.objects.filter(user=user, kind=SecurityEvent.Kind.UPLOAD_BLOCK)
                      .order_by("-created_at").values_list("created_at", flat=True).first())
        if last_block and last_block > since:
            since = last_block
        recent = SecurityEvent.objects.filter(user=user, kind=SecurityEvent.Kind.BAD_IMAGE, created_at__gt=since).count()
        if recent < settings.BAD_IMAGES_LIMIT:
            return "ok"
        minutes = settings.BAD_IMAGES_BLOCK_MINUTES
        user.upload_blocked_until = timezone.now() + timedelta(minutes=minutes)
        user.upload_blocks += 1
        fields = ["upload_blocked_until", "upload_blocks"]
        SecurityEvent.objects.create(user=user, kind=SecurityEvent.Kind.UPLOAD_BLOCK,
                                     detail=f"{recent} fotos que no son pedigríes; {minutes} min")
        append(action="security.upload_block", actor_label="Sistema", object_type=user._meta.label, object_id=str(user.pk),
               summary=f"Subidas de {user.display_name} bloqueadas {minutes} min: {recent} fotos que no son pedigríes")
        outcome = "blocked"
        if user.upload_blocks >= settings.UPLOAD_BLOCKS_BEFORE_REVIEW and user.status == User.Status.ACTIVE:
            user.status = User.Status.REVIEW
            fields.append("status")
            SecurityEvent.objects.create(user=user, kind=SecurityEvent.Kind.REVIEW,
                                         detail=f"{user.upload_blocks} bloqueos por fotos no válidas")
            append(action="account.review", actor_label="Sistema", object_type=user._meta.label, object_id=str(user.pk),
                   summary=f"Cuenta {user.display_name} enviada a revisión: {user.upload_blocks} bloqueos por fotos no válidas")
            outcome = "review"
        user.save(update_fields=fields)
    if outcome == "review":
        notify(user, lambda: (_("Tu cuenta está en revisión"),
                              _("Subiste varias veces fotos que no son pedigríes de palomas. Un administrador revisará tu cuenta y te contactará.")),
               url="/cuenta/", email=True)
    else:
        notify(user, lambda: (_("Subidas en pausa durante 1 hora"),
                              _("Varias fotos seguidas no eran pedigríes de palomas. Podrás volver a subir dentro de una hora.")),
               url="/cuenta/")
    return outcome
