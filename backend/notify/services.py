"""Avisos en la web, correos y campañas."""
from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives, get_connection
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.template.loader import render_to_string
from django.urls import translate_url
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
    path = "/avisos/baja/%s/" % signing.dumps(user.pk, salt=UNSUB_SALT)
    return absolute(localized(path, user_language(user)))


def localized(url: str, language: str) -> str:
    """La misma página en el idioma de la cuenta: /caso/5/ ↔ /en/caso/5/. Lo que no es una página queda igual."""
    if not url.startswith("/"):
        return url
    origin = translation.get_language_from_path(url) or settings.LANGUAGE_CODE
    if origin == language:
        return url
    with translation.override(origin):
        return translate_url(url, language)


def user_language(user) -> str:
    return "en" if user.language == "en" else "es"


def greeting(user) -> str:
    name = (user.loft_name or user.name or "").strip()
    return _("Hola, %(name)s:") % {"name": name} if name else ""


def render_email(subject, body, url="", button="", unsubscribe="", greeting="", reason="", links=()):
    """Devuelve (texto, html) en el idioma activo. El HTML se adapta a móvil y a escritorio.

    `reason` cambia la frase del pie («recibes este correo porque…») y `links` añade enlaces al pie, como
    [(texto, dirección), …]: los usan los correos a organizadores del directorio."""
    language = (translation.get_language() or "es")[:2]
    paragraphs = [p.strip() for p in str(body).replace("\r", "").split("\n\n") if p.strip()]
    reason = str(reason) or (_("Recibes las novedades de LoftProof porque aceptaste recibirlas.") if unsubscribe
                             else _("Recibes este correo porque tienes una cuenta en LoftProof."))
    links = [(str(label), absolute(localized(link, language))) for label, link in links]
    context = {"subject": subject, "paragraphs": paragraphs, "url": absolute(localized(url, language)),
               "button": str(button or _("Abrir en LoftProof")), "unsubscribe": unsubscribe, "greeting": greeting,
               "preheader": paragraphs[0][:140] if paragraphs else "", "reason": reason, "lang": language,
               "contact": settings.CONTACT_EMAIL, "site": settings.SITE_URL, "links": links,
               "postal": settings.MAIL_POSTAL_ADDRESS}
    text = "\n\n".join(([greeting] if greeting else []) + paragraphs)
    if context["url"]:
        text += f"\n\n{context['button']}: {context['url']}"
    text += f"\n\nLoftProof · {settings.CONTACT_EMAIL}"
    if settings.MAIL_POSTAL_ADDRESS:
        text += f"\n{settings.MAIL_POSTAL_ADDRESS}"
    text += f"\n{reason}"
    if unsubscribe:
        text += "\n" + _("Para no recibir más novedades: %(url)s") % {"url": unsubscribe}
    for label, link in links:
        text += f"\n{label}: {link}"
    return text, render_to_string("notify/email.html", context)


def _message(to, subject, text, html, unsubscribe="", connection=None):
    headers = {"List-Unsubscribe": f"<{unsubscribe}>"} if unsubscribe else {}
    msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to], headers=headers, connection=connection)
    if html:
        msg.attach_alternative(html, "text/html")
    return msg


def send_now(to, subject, body, url="", button="", greeting="", reason="", links=()):
    """Correo inmediato, en el idioma activo. Devuelve False si el servidor de correo falla."""
    text, html = render_email(subject, body, url, button, greeting=greeting, reason=reason, links=links)
    try:
        _message(to, subject, text, html).send()
        return True
    except Exception:  # noqa: BLE001 — un fallo del correo no debe romper la página
        return False


def queue_email(user, subject, body, url="", marketing=False, button=""):
    """Prepara un correo para la cola. Se llama con el idioma de la cuenta ya activado."""
    unsub = unsubscribe_url(user) if marketing else ""
    subject = " ".join(str(subject).split())[:200]  # puede llevar el nombre de un palomar: nunca saltos de línea
    text, html = render_email(subject, body, url, button, unsubscribe=unsub, greeting=greeting(user))
    return EmailJob(user=user, to_email=user.email, subject=subject, text=text, html=html, unsubscribe_url=unsub)


def notify(user, make, url="", email=False, kind=Notification.Kind.SERVICE, button=""):
    """Crea un aviso en la web (y opcionalmente un correo) en el idioma del usuario.
    `make` es una función que devuelve (título, texto); se llama con el idioma ya activado."""
    with translation.override(user_language(user)):
        title, body = make()
        note = Notification.objects.create(user=user, kind=kind, title=str(title)[:160], body=str(body), url=url)
        if email and user.is_active:
            queue_email(user, str(title), str(body), url, button=button).save()
    return note


def email_user(user, make, url="", button="", now=False):
    """Solo correo, sin aviso en la web, en el idioma de la cuenta. `make` devuelve (asunto, texto).

    Con now=True sale en el momento (enlaces que la persona espera: activar, contraseña) y devuelve si se
    pudo enviar. Si no, entra en la cola como los demás."""
    with translation.override(user_language(user)):
        subject, body = (str(part) for part in make())
        if now:
            return send_now(user.email, subject, body, url, button, greeting=greeting(user))
        queue_email(user, subject, body, url, button=button).save()
    return True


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
            with translation.override(user_language(user)):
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
