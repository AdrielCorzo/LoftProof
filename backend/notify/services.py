"""Avisos en la web, correos y campañas."""
from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives, get_connection
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.template.loader import render_to_string
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from accounts.models import User
from ledger.services import append

from .models import Campaign, EmailJob, Notification

UNSUB_SALT = "loftproof.unsubscribe"


def absolute(url: str) -> str:
    if not url:
        return ""
    return url if url.startswith(("http://", "https://")) else settings.SITE_URL + url


def unsubscribe_url(user) -> str:
    return absolute("/avisos/baja/%s/" % signing.dumps(user.pk, salt=UNSUB_SALT))


def render_email(subject, body, url="", button="", unsubscribe=""):
    """Devuelve (texto, html). El HTML se adapta a móvil y a escritorio."""
    paragraphs = [p.strip() for p in str(body).replace("\r", "").split("\n\n") if p.strip()]
    context = {"subject": subject, "paragraphs": paragraphs, "url": absolute(url),
               "button": button or _("Abrir en LoftProof"), "unsubscribe": unsubscribe,
               "contact": settings.CONTACT_EMAIL, "site": settings.SITE_URL}
    text = "\n\n".join(paragraphs)
    if context["url"]:
        text += f"\n\n{context['button']}: {context['url']}"
    text += "\n\n— LoftProof · " + settings.CONTACT_EMAIL
    if unsubscribe:
        text += "\n" + _("Para no recibir más novedades: %(url)s") % {"url": unsubscribe}
    return text, render_to_string("notify/email.html", context)


def _message(to, subject, text, html, unsubscribe="", connection=None):
    headers = {"List-Unsubscribe": f"<{unsubscribe}>"} if unsubscribe else {}
    msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to], headers=headers, connection=connection)
    if html:
        msg.attach_alternative(html, "text/html")
    return msg


def send_now(to, subject, body, url="", button=""):
    """Correo inmediato (contraseña, activación). Devuelve False si el servidor de correo falla."""
    text, html = render_email(subject, body, url, button)
    try:
        _message(to, subject, text, html).send()
        return True
    except Exception:  # noqa: BLE001 — un fallo del correo no debe romper la página
        return False


def queue_email(user, subject, body, url="", marketing=False):
    unsub = unsubscribe_url(user) if marketing else ""
    text, html = render_email(subject, body, url, unsubscribe=unsub)
    return EmailJob(user=user, to_email=user.email, subject=subject[:200], text=text, html=html, unsubscribe_url=unsub)


def notify(user, make, url="", email=False, kind=Notification.Kind.SERVICE):
    """Crea un aviso en la web (y opcionalmente un correo) en el idioma del usuario.
    `make` es una función que devuelve (título, texto); se llama con el idioma ya activado."""
    with translation.override(user.language or "es"):
        title, body = make()
        note = Notification.objects.create(user=user, kind=kind, title=str(title)[:160], body=str(body), url=url)
        if email and user.is_active:
            queue_email(user, str(title), str(body), url).save()
    return note


def send_pending(limit=200):
    """Envía los correos en cola. Seguro aunque se ejecute dos veces a la vez."""
    sent = failed = 0
    with transaction.atomic():
        jobs = list(EmailJob.objects.select_for_update(skip_locked=True)
                    .filter(sent_at__isnull=True, attempts__lt=3).order_by("id")[:limit])
        if not jobs:
            return 0, 0
        connection = get_connection()
        try:
            connection.open()
        except Exception as exc:  # noqa: BLE001
            EmailJob.objects.filter(pk__in=[j.pk for j in jobs]).update(error=str(exc)[:300])
            return 0, len(jobs)
        for job in jobs:
            job.attempts += 1
            try:
                _message(job.to_email, job.subject, job.text, job.html, job.unsubscribe_url, connection).send()
                job.sent_at, job.error = timezone.now(), ""
                sent += 1
            except Exception as exc:  # noqa: BLE001
                job.error = str(exc)[:300]
                failed += 1
            job.save(update_fields=["attempts", "sent_at", "error"])
        connection.close()
    return sent, failed


def campaign_recipients(campaign):
    from pigeons.models import Pigeon

    qs = User.objects.filter(is_active=True).exclude(status=User.Status.CLOSED)
    if campaign.kind == Campaign.Kind.MARKETING:
        qs = qs.filter(marketing_opt_in=True)
    if campaign.audience == Campaign.Audience.OWNERS:
        qs = qs.filter(Exists(Pigeon.objects.filter(owner=OuterRef("pk"))))
    if campaign.country:
        qs = qs.filter(country=campaign.country.upper())
    return qs


def _texts(campaign, language):
    if language == "en":
        return campaign.subject_en, campaign.body_en
    return campaign.subject_es, campaign.body_es


def send_campaign(campaign, by=None):
    """Crea los avisos y encola los correos. No se puede enviar dos veces."""
    with transaction.atomic():
        campaign = Campaign.objects.select_for_update().get(pk=campaign.pk)
        if campaign.status == Campaign.Status.SENT:
            return campaign
        marketing = campaign.kind == Campaign.Kind.MARKETING
        total = emails = 0
        notes, jobs = [], []
        for user in campaign_recipients(campaign).iterator(chunk_size=500):
            with translation.override(user.language or "es"):
                subject, body = _texts(campaign, user.language)
                if campaign.send_notification:
                    notes.append(Notification(user=user, kind=campaign.kind, title=subject[:160], body=body,
                                              url=campaign.link_url))
                if campaign.send_email:
                    jobs.append(queue_email(user, subject, body, campaign.link_url, marketing=marketing))
                    emails += 1
            total += 1
            if len(notes) >= 500:
                Notification.objects.bulk_create(notes)
                notes = []
            if len(jobs) >= 500:
                EmailJob.objects.bulk_create(jobs)
                jobs = []
        Notification.objects.bulk_create(notes)
        EmailJob.objects.bulk_create(jobs)
        campaign.status, campaign.sent_at = Campaign.Status.SENT, timezone.now()
        campaign.recipients, campaign.emails_queued = total, emails
        campaign.save(update_fields=["status", "sent_at", "recipients", "emails_queued"])
        append(action="campaign.send", actor=by, object_type=campaign._meta.label, object_id=str(campaign.pk),
               summary=f"Envió la campaña «{campaign.name}» a {total} cuentas ({emails} emails)")
    return campaign
