"""Correos a los organizadores de las fichas: la bienvenida (ficha publicada, usuario y enlace para crear la
contraseña), la invitación a subir resultados y el recordatorio anual.

Los textos se editan en el panel (Marketing y avisos → Correos a organizadores) y empiezan desactivados: mientras
un correo no esté activo, no sale ninguno. Cada correo lleva al pie los enlaces para dejar de recibirlos y para
eliminar la ficha y el usuario.

Qué lo dispara: el temporizador diario (`manage.py correos_directorio`) o la acción «Enviar el aviso de ficha
publicada» del panel. Se detiene desactivando el correo. No se repite: cada envío queda apuntado en la ficha
(notified_at, results_invited_at, reminded_at) dentro de la misma transacción que lo encola.
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Coalesce
from django.utils import formats, timezone, translation
from django.utils.translation import gettext as _

from ledger.services import append
from notify.models import EmailJob
from notify.services import absolute, localized, render_email, send_now

from . import services
from .models import Listing, OutreachEmail

REMIND_EVERY_DAYS = 330      # un recordatorio por temporada
SKIP_IF_CONFIRMED_DAYS = 90  # quien acaba de actualizar su ficha no necesita recordatorio


def template(key):
    return OutreachEmail.objects.filter(key=key).first()


def _fill(text, listing, user=None):
    values = {
        "{usuario}": user.email if user is not None else listing.contact_email,
        "{nombre}": listing.name,
        "{tipo}": "one loft" if listing.is_one_loft else "club",
        "{lugar}": listing.place,
        "{fecha}": formats.date_format(listing.reviewed_at, "DATE_FORMAT") if listing.reviewed_at else "",
        "{temporada}": str(listing.season),
    }
    for mark, value in values.items():
        text = text.replace(mark, value)
    return text


def texts(tpl, listing, user=None):
    """(asunto, texto, botón) en el idioma del organizador, con los datos de la ficha. Se llama con ese idioma
    ya activado."""
    lang = "en" if listing.language == "en" else "es"
    subject = _fill(getattr(tpl, f"subject_{lang}"), listing, user)
    body = _fill(getattr(tpl, f"body_{lang}"), listing, user)
    return " ".join(subject.split())[:200], body, getattr(tpl, f"button_{lang}")


def _footer(listing, optout, remove):
    reason = _("Recibes este correo porque %(name)s aparece en el directorio de LoftProof y este es su email de "
               "contacto público.") % {"name": listing.name}
    links = [(_("No recibir más correos sobre esta ficha"), optout),
             (_("Eliminar mi ficha y mi usuario de LoftProof"), remove)]
    return reason, links


def blocker(listing, tpl):
    """Por qué no se le puede escribir a esta ficha, o «» si se puede."""
    if tpl is None or not tpl.active:
        return "el correo está desactivado"
    if listing.status != Listing.Status.PUBLISHED:
        return "la ficha no está publicada"
    if listing.email_opt_out:
        return "pidió no recibir correos"
    if not listing.contact_email:
        return "no tiene email de contacto"
    if tpl.key == OutreachEmail.Key.LISTED and listing.notified_at:
        return "ya recibió el aviso"
    if tpl.key != OutreachEmail.Key.LISTED and not listing.notified_at:
        return "todavía no recibió el primer aviso"
    if tpl.key == OutreachEmail.Key.RESULTS and listing.results_invited_at:
        return "ya recibió la invitación"
    return ""


@transaction.atomic
def send(listing, key, by=None):
    """Encola el correo para el organizador de la ficha. Devuelve «» si se encoló o el motivo por el que no."""
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    tpl = template(key)
    reason = blocker(listing, tpl)
    if reason:
        return reason
    user = services.ensure_account(listing)
    lang = "en" if listing.language == "en" else "es"
    with translation.override(lang):
        subject, body, button = texts(tpl, listing, user)
        optout = services.optout_path(listing)
        why, links = _footer(listing, optout, services.remove_path(listing))
        text, html = render_email(subject, body, services.entry_path(listing, user), button,
                                  greeting=_("Hola, %(name)s:") % {"name": listing.name}, reason=why, links=links)
        unsubscribe = absolute(localized(optout, lang))
    EmailJob.objects.create(user=user, to_email=listing.contact_email, subject=subject, text=text, html=html,
                            unsubscribe_url=unsubscribe)
    stamp = {OutreachEmail.Key.LISTED: "notified_at", OutreachEmail.Key.YEARLY: "reminded_at",
             OutreachEmail.Key.RESULTS: "results_invited_at"}[key]
    setattr(listing, stamp, timezone.now())
    listing.save(update_fields=[stamp, "updated_at"])
    append(action=f"directory.email.{key}", actor=by, object_type=listing._meta.label, object_id=str(listing.pk),
           summary=f"Correo «{tpl.get_key_display()}» en cola para la ficha «{listing.name}»")
    return ""


def pending_listed():
    """Fichas publicadas a las que todavía no se les avisó."""
    return (Listing.objects.filter(status=Listing.Status.PUBLISHED, notified_at__isnull=True, email_opt_out=False)
            .exclude(contact_email="").order_by("id"))


def due_yearly(now=None):
    """Fichas a las que toca el recordatorio: hace casi un año del último correo y no acaban de actualizarla."""
    now = now or timezone.now()
    last_email = Coalesce("reminded_at", "notified_at")
    return (Listing.objects.filter(status=Listing.Status.PUBLISHED, email_opt_out=False, notified_at__isnull=False)
            .exclude(contact_email="").annotate(last_email=last_email)
            .filter(last_email__lte=now - timedelta(days=REMIND_EVERY_DAYS))
            .filter(Q(confirmed_at__isnull=True) | Q(confirmed_at__lte=now - timedelta(days=SKIP_IF_CONFIRMED_DAYS)))
            .order_by("id"))


def due_results(now=None):
    """Fichas a las que toca la invitación a subir resultados: pasaron unos días desde la bienvenida, todavía no
    subieron ninguno y no se les invitó antes."""
    now = now or timezone.now()
    wait = timedelta(days=settings.DIRECTORY_RESULTS_INVITE_DAYS)
    return (Listing.objects.filter(status=Listing.Status.PUBLISHED, email_opt_out=False,
                                   notified_at__lte=now - wait, results_invited_at__isnull=True,
                                   results_uploads__isnull=True)
            .exclude(contact_email="").order_by("id"))


def run(limit=None):
    """Lo que hace el temporizador diario: primeros avisos y recordatorios anuales, hasta `limit` correos.
    Devuelve {situación: enviados}. Con el correo desactivado no hace nada."""
    limit = settings.DIRECTORY_EMAILS_PER_RUN if limit is None else limit
    sent = {OutreachEmail.Key.LISTED: 0, OutreachEmail.Key.RESULTS: 0, OutreachEmail.Key.YEARLY: 0}
    for key, queryset in ((OutreachEmail.Key.LISTED, pending_listed()), (OutreachEmail.Key.RESULTS, due_results()),
                          (OutreachEmail.Key.YEARLY, due_yearly())):
        tpl = template(key)
        if tpl is None or not tpl.active:
            continue
        for listing in queryset[:max(0, limit - sum(sent.values()))]:
            if not send(listing, key):
                sent[key] += 1
    return sent


def send_test(tpl, to_email, language):
    """Una prueba al administrador con una ficha de ejemplo. Los enlaces del pie no eliminan nada."""
    sample = (Listing.objects.filter(status=Listing.Status.PUBLISHED).order_by("id").first()
              or Listing(kind=Listing.Kind.ONE_LOFT, name="Example Classic One Loft Race", country="US", region="FL",
                         city="Ocala", season=timezone.localdate().year, reviewed_at=timezone.localdate()))
    sample.language = "en" if language == "en" else "es"
    with translation.override(sample.language):
        subject, body, button = texts(tpl, sample)
        why, links = _footer(sample, "/one-loft/", "/one-loft/")
        return send_now(to_email, "[PRUEBA] " + subject, body, "/one-loft/", button,
                        greeting=_("Hola, %(name)s:") % {"name": sample.name}, reason=why, links=links)
