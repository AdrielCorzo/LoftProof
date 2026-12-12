"""Recordatorio del cierre de declaraciones a los palomeros (correo automático «deadline»).

A quién: cuentas activas de criadores y competidores que no lo desactivaron, con la región de su última pareja o,
si no tienen parejas, la de su país. Solo regiones disponibles y con las fechas confirmadas en el panel.

Cuándo, contando hacia atrás desde el cierre (primer día de la temporada de pichones, loft/deadlines.py):
- Quien todavía no subió nada a su palomar: uno cada semana durante las DEADLINE_REMINDER_WEEKS semanas anteriores
  al cierre (8; 0 = sin tope) y el último el día anterior. Con tope, nadie recibe correos todo el año.
- Quien ya subió algo (palomas, parejas o pichones): solo el de una semana antes, el penúltimo.

Qué lo dispara: el temporizador diario del directorio (`manage.py recordatorios_cierre`). Se detiene apagando el
correo en el panel (Marketing y avisos → Correos automáticos a palomeros). No se repite: cada envío guarda en la
cuenta la fecha prevista de ese recordatorio (deadline_reminded_on). Si un día no corre, el siguiente lo recupera
dentro de la misma semana.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil

from django.conf import settings
from django.core import signing
from django.db.models import Exists, OuterRef
from django.urls import reverse
from django.utils import formats, timezone, translation
from django.utils.translation import gettext as _

from accounts.models import User
from notify import emails
from notify.models import AutoEmail, EmailJob
from notify.services import absolute, greeting, localized, render_email, user_language
from pigeons.models import Pigeon, Region

from .models import LoftBird, Pair

UNSUB_SALT = "loftproof.deadline-reminders"
ROLES = (User.Role.BREEDER, User.Role.RACER)


@dataclass(frozen=True)
class Reminder:
    kind: str          # «weekly», «last» u «one_week»
    slot: date         # fecha prevista de este recordatorio
    deadline: date
    days_left: int


def slot_for(today, deadline, has_data, weeks=None):
    """El recordatorio que toca hoy, o None. weeks: tope de semanas antes del cierre (0 o None = sin tope)."""
    days_left = (deadline - today).days
    if days_left < 1:
        return None
    if has_data:
        if 2 <= days_left <= 7:
            return Reminder("one_week", deadline - timedelta(days=7), deadline, days_left)
        return None
    if days_left == 1:
        return Reminder("last", deadline - timedelta(days=1), deadline, days_left)
    week = ceil(days_left / 7)
    if weeks and week > weeks:
        return None
    return Reminder("weekly", deadline - timedelta(days=7 * week), deadline, days_left)


def region_for(user, regions):
    """La región de su última pareja o la de su país, si está disponible y con fechas confirmadas."""
    code = user.last_region or (user.country or "").lower()
    return regions.get(code)


def recipients():
    last_region = (Pair.objects.filter(season__user=OuterRef("pk"), region__isnull=False)
                   .order_by("-created_at", "-pk").values("region__code")[:1])
    has_data = (Exists(LoftBird.objects.filter(user=OuterRef("pk")))
                | Exists(Pair.objects.filter(season__user=OuterRef("pk")))
                | Exists(Pigeon.objects.filter(owner=OuterRef("pk"))))
    return (User.objects.filter(is_active=True, status=User.Status.ACTIVE, deadline_reminders=True, role__in=ROLES)
            .exclude(email="").annotate(last_region=last_region, has_data=has_data).order_by("id"))


def verified_regions():
    return {region.code: region for region in Region.available().filter(dates_verified=True)}


def due(today=None):
    """[(cuenta, región, recordatorio)] de lo que toca enviar hoy."""
    today = today or timezone.localdate()
    regions = verified_regions()
    if not regions:
        return []
    weeks = settings.DEADLINE_REMINDER_WEEKS
    pending = []
    for user in recipients():
        region = region_for(user, regions)
        if region is None:
            continue
        reminder = slot_for(today, region.deadline(region.open_season(today)), user.has_data, weeks)
        if reminder and user.deadline_reminded_on != reminder.slot:
            pending.append((user, region, reminder))
    return pending


def unsubscribe_path(user):
    return reverse("web:deadline_unsubscribe", args=[signing.dumps(user.pk, salt=UNSUB_SALT)])


def read_unsubscribe(token):
    try:
        return User.objects.filter(pk=signing.loads(token, salt=UNSUB_SALT)).first()
    except signing.BadSignature:
        return None


def texts(reminder, region):
    """(asunto, texto, botón) en el idioma activo."""
    when = formats.date_format(reminder.deadline, "DATE_FORMAT")
    if reminder.kind == "one_week":
        subject, body = emails.deadline_one_week(region.name, when)
        return subject, body, emails.BUTTON_REVIEW_LOFT
    if reminder.kind == "last":
        subject, body = emails.deadline_last(region.name, when)
    else:
        subject, body = emails.deadline_weekly(region.name, when, reminder.days_left)
    return subject, body, emails.BUTTON_DECLARE


def build(user, region, reminder):
    """El correo en el idioma de la cuenta, con su enlace para no recibir más recordatorios."""
    lang = user_language(user)
    with translation.override(lang):
        subject, body, button = texts(reminder, region)
        subject = " ".join(str(subject).split())[:200]
        unsubscribe = absolute(localized(unsubscribe_path(user), lang))
        why = _("Recibes este recordatorio porque tienes un palomar en LoftProof y en %(region)s se declaran las "
                "parejas antes de la temporada de pichones.") % {"region": region.name}
        text, html = render_email(subject, str(body), reverse("web:seasons"), button, greeting=greeting(user),
                                  reason=why, links=[(_("No recibir más recordatorios del cierre"), unsubscribe)])
    return EmailJob(user=user, to_email=user.email, subject=subject, text=text, html=html,
                    unsubscribe_url=unsubscribe)


def run(today=None, limit=None):
    """Encola los recordatorios de hoy, hasta `limit`. Devuelve cuántos. Con el correo apagado no hace nada."""
    if not AutoEmail.is_active(AutoEmail.Key.DEADLINE):
        return 0
    limit = settings.DEADLINE_REMINDERS_PER_RUN if limit is None else limit
    sent = 0
    for user, region, reminder in due(today)[:max(0, limit)]:
        build(user, region, reminder).save()
        User.objects.filter(pk=user.pk).update(deadline_reminded_on=reminder.slot)
        sent += 1
    return sent


def opt_out(user):
    user.deadline_reminders = False
    user.save(update_fields=["deadline_reminders"])


def reach(today=None):
    """Para el panel: {«weekly»/«last»/«one_week»: cuentas} a las que llegaría hoy."""
    counts = {"weekly": 0, "last": 0, "one_week": 0}
    for _user, _region, reminder in due(today):
        counts[reminder.kind] += 1
    return counts


def send_test(to_email, language):
    """Una prueba al administrador con la región por defecto: el semanal, el del último día y el de una semana."""
    from notify.services import send_now

    region = Region.default()
    today = timezone.localdate()
    deadline = region.deadline(region.open_season(today))
    sent = 0
    for reminder in (Reminder("weekly", today, deadline, max(2, (deadline - today).days)),
                     Reminder("one_week", today, deadline, 7), Reminder("last", today, deadline, 1)):
        with translation.override("en" if language == "en" else "es"):
            subject, body, button = texts(reminder, region)
            sent += send_now(to_email, "[PRUEBA] " + str(subject), str(body), reverse("web:seasons"), button)
    return sent
