"""Reglas del directorio: auditar y publicar una ficha, la cuenta del organizador, sus cambios, la baja de correos
y la eliminación de la ficha y del perfil."""
from dataclasses import dataclass
from datetime import date

from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.urls import reverse
from django.utils import formats, timezone, translation
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import User
from ledger.services import append

from .models import Audit, Listing

TOKEN_SALT = "loftproof.directory"
SETUP_SALT = "loftproof.directory.password"
# El enlace para entrar o eliminar caduca; el de dejar de recibir correos, no (tiene que valer siempre).
TOKEN_MAX_AGE = 60 * 60 * 24 * 400


class DirectoryError(Exception):
    """No se puede hacer lo pedido; el mensaje dice por qué."""


# ---------------------------------------------------------------- auditoría y publicación
def record_audit(listing, *, sources, result=Audit.Result.COMPLETE, notes="", auditor=None, date=None, **checks):
    audit = Audit(listing=listing, sources=sources, notes=notes, auditor=auditor, result=result,
                  date=date or timezone.localdate(), **checks)
    audit.full_clean()
    audit.save()
    return audit


def publish(listing, by=None):
    """Publica la ficha. Solo si su última auditoría está completa."""
    audit = listing.latest_audit
    if listing.status == Listing.Status.REMOVED:
        raise DirectoryError("El organizador pidió eliminar esta ficha: no se vuelve a publicar.")
    if audit is None or not audit.is_complete:
        raise DirectoryError("Falta una auditoría completa: sin ella la ficha no se publica.")
    listing.status, listing.reviewed_at, listing.needs_review = Listing.Status.PUBLISHED, audit.date, False
    listing.save(update_fields=["status", "reviewed_at", "needs_review", "updated_at"])
    append(action="directory.publish", actor=by, object_type=listing._meta.label, object_id=str(listing.pk),
           summary=f"Publicó la ficha «{listing.name}» (auditoría del {audit.date:%Y-%m-%d})")
    return listing


def unpublish(listing, by=None):
    if listing.status != Listing.Status.PUBLISHED:
        return listing
    listing.status = Listing.Status.DRAFT
    listing.save(update_fields=["status", "updated_at"])
    append(action="directory.unpublish", actor=by, object_type=listing._meta.label, object_id=str(listing.pk),
           summary=f"Retiró del directorio la ficha «{listing.name}»")
    return listing


# ---------------------------------------------------------------- enlaces del organizador
def token_for(listing) -> str:
    return signing.dumps(listing.pk, salt=TOKEN_SALT)


def listing_from_token(token, max_age=None):
    try:
        pk = signing.loads(token, salt=TOKEN_SALT, max_age=max_age)
    except signing.BadSignature:
        return None
    return Listing.objects.filter(pk=pk).first()


def manage_path(listing) -> str:
    return reverse("web:listing_manage", args=[token_for(listing)])


def optout_path(listing) -> str:
    return reverse("web:listing_optout", args=[token_for(listing)])


def remove_path(listing) -> str:
    return reverse("web:listing_remove", args=[token_for(listing)])


# ---------------------------------------------------------------- cuenta del organizador
def ensure_account(listing):
    """La cuenta del organizador: la que ya tenga ese email o una nueva sin contraseña, que el organizador elige
    desde el enlace que le llega a ese mismo email."""
    if listing.account_id:
        return listing.account
    if not listing.contact_email:
        raise DirectoryError("La ficha no tiene email de contacto.")
    user = User.objects.filter(email=listing.contact_email).first()
    created = user is None
    if created:
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    listing.contact_email, None, name=listing.name[:120], loft_name=listing.name[:120],
                    country=listing.country, role=User.Role.ORGANIZER, language=listing.language)
        except IntegrityError:  # otra petición la creó a la vez
            user, created = User.objects.get(email=listing.contact_email), False
    listing.account, listing.account_created = user, created
    listing.save(update_fields=["account", "account_created", "updated_at"])
    if created:
        append(action="directory.account", object_type=listing._meta.label, object_id=str(listing.pk),
               summary=f"Creó la cuenta de organizador de la ficha «{listing.name}»")
    return user


def claim_email(listing, email):
    """Una ficha sin email de contacto recibe el que escribe su organizador desde el enlace que se le pasó por
    otro medio. Solo una vez: con email puesto, el enlace ya no deja cambiarlo."""
    if listing.status == Listing.Status.REMOVED or listing.contact_email or listing.account_id:
        raise DirectoryError("La ficha ya tiene un email de contacto.")
    listing.contact_email = email.strip().lower()
    if not listing.notified_at:
        listing.notified_at = timezone.now()  # ya se le avisó por otro medio: no hace falta la bienvenida
    listing.save(update_fields=["contact_email", "notified_at", "updated_at"])
    append(action="directory.claim_email", object_type=listing._meta.label, object_id=str(listing.pk),
           summary=f"«{listing.name}» puso su email de contacto desde el enlace del organizador")
    return listing


def invitation_text(listing) -> str:
    """Mensaje para enviar por WhatsApp, SMS o el formulario de contacto a un organizador sin email público."""
    from django.conf import settings

    link = settings.SITE_URL + manage_path(listing)
    return (f"Hello, this is LoftProof (loftproof.com). {listing.name} is now listed in our free directory of one "
            f"loft races and clubs. Open this link, enter your email and you get a user to correct your listing "
            f"and upload your results: {link}\n\n"
            f"Hola, somos LoftProof (loftproof.com). {listing.name} ya aparece en nuestro directorio gratuito de "
            f"one loft y clubes. Abre este enlace, escribe tu email y recibes un usuario para corregir tu ficha y "
            f"subir tus resultados: {link}")


# ---------------------------------------------------------------- pedigríes de los participantes
@dataclass(frozen=True)
class PedigreeDeadline:
    """Hasta cuándo conviene que los participantes declaren parejas y pichones.

    kind «intake»: el one loft empieza a recibir pichones ese día. kind «region»: ese día empieza la temporada de
    pichones del país y lo declarado después no cuenta para el ranking de parejas (loft/deadlines.py)."""
    date: date
    kind: str
    region: object = None


def pedigree_deadline(listing, today=None, regions=None):
    """La fecha límite más próxima que todavía no pasó, o None si no hay ninguna. `regions` es una caché
    {país: región} para no repetir la consulta al recorrer muchas fichas."""
    from pigeons.models import Region

    today = today or timezone.localdate()
    options = []
    if listing.is_one_loft and listing.intake_from and listing.intake_from > today:
        options.append(PedigreeDeadline(listing.intake_from, "intake"))
    country = (listing.country or "").lower()
    if regions is not None and country in regions:
        region = regions[country]
    else:
        region = Region.available().filter(code=country).first() if country else None
        if regions is not None:
            regions[country] = region
    if region is not None:
        options.append(PedigreeDeadline(region.deadline(region.open_season(today)), "region", region))
    return min(options, key=lambda option: option.date) if options else None


def referral_code(listing) -> str:
    """El código de invitación del organizador, si su cuenta puede recibir créditos por invitar; si no, «»."""
    account = listing.account if listing.account_id else None
    if account is None or not account.is_active or account.status != User.Status.ACTIVE:
        return ""
    return account.referral_code or ""


def participants_link(listing, language) -> str:
    """El registro gratis con el código de invitación del organizador: quien se registra con él le da créditos."""
    with translation.override(language):
        path = reverse("web:signup")
    from django.conf import settings

    code = referral_code(listing)
    return settings.SITE_URL + path + (f"?ref={code}" if code else "")


def participants_texts(listing, today=None):
    """(español, inglés): el mensaje que el organizador manda a sus participantes por email, WhatsApp o su grupo."""
    deadline = pedigree_deadline(listing, today)
    texts = []
    for language in ("es", "en"):
        link = participants_link(listing, language)
        with translation.override(language):
            when = formats.date_format(deadline.date, "DATE_FORMAT") if deadline else ""
        if language == "es":
            before = f" antes del {when}" if when else " antes de la inscripción"
            start = (f"Antes de enviar tus pichones a {listing.name}" if listing.is_one_loft else
                     f"Para la temporada de {listing.name}")
            texts.append(
                f"{start}: crea gratis tu palomar en LoftProof y declara tus "
                f"parejas reproductoras y los pichones de cada pareja, con sus anillas,{before}. Así cada paloma que "
                f"vuela con nosotros queda con su pedigrí real y, si gana o sale a subasta, ya están los resultados de "
                f"sus padres, hermanos y primos. Si tienes los apuntes en una libreta, basta con una foto. {link}")
        else:
            before = f" before {when}" if when else " before entries close"
            start = (f"Before you send your youngsters to {listing.name}" if listing.is_one_loft else
                     f"For the {listing.name} season")
            texts.append(
                f"{start}: create your free loft on LoftProof and enter "
                f"your breeding pairs and each pair's youngsters, with their band numbers,{before}. That way every "
                f"bird that flies with us has its real pedigree on record, and if it wins or goes to auction, the "
                f"results of its parents, siblings and cousins are already there. If your records are in a notebook, "
                f"a photo is enough. {link}")
    return tuple(texts)


def password_path(user) -> str:
    """Enlace para elegir contraseña. Vale también para una cuenta que todavía no tiene ninguna."""
    return reverse("web:password_reset_confirm", kwargs={
        "uidb64": urlsafe_base64_encode(force_bytes(user.pk)), "token": default_token_generator.make_token(user)})


def setup_token(listing, user) -> str:
    return signing.dumps({"l": listing.pk, "u": user.pk}, salt=SETUP_SALT)


def setup_path(listing, user) -> str:
    """Enlace del correo de bienvenida: abre la página donde el organizador crea su contraseña. Solo sirve
    mientras la cuenta no tenga contraseña (un solo uso) y caduca a los DIRECTORY_PASSWORD_LINK_DAYS días."""
    return reverse("web:listing_password", args=[setup_token(listing, user)])


def read_setup_token(token):
    """(ficha, cuenta, caducado). (None, None, False) si el enlace no es nuestro o ya no corresponde."""
    from django.conf import settings

    expired = False
    try:
        data = signing.loads(token, salt=SETUP_SALT, max_age=settings.DIRECTORY_PASSWORD_LINK_DAYS * 86400)
    except signing.SignatureExpired:
        expired = True
        data = signing.loads(token, salt=SETUP_SALT)
    except signing.BadSignature:
        return None, None, False
    listing = Listing.objects.filter(pk=data.get("l")).exclude(status=Listing.Status.REMOVED).first()
    if listing is None or listing.account_id != data.get("u"):
        return None, None, False
    return listing, listing.account, expired


def entry_path(listing, user) -> str:
    """Adónde lleva el botón de un correo: a crear la contraseña si todavía no tiene, o a su ficha."""
    if not user.has_usable_password():
        return setup_path(listing, user)
    return reverse("web:listing_edit", args=[listing.slug])


def accept_rules(user, ip=None, user_agent=""):
    """El organizador acepta las normas para one loft y clubes y las políticas generales vigentes."""
    from legal.models import PolicyVersion
    from legal.services import accept

    for kind in PolicyVersion.Kind.values:
        policy = PolicyVersion.current(kind)
        if policy:
            accept(user, policy, ip=ip, user_agent=user_agent)


def can_edit(user, listing) -> bool:
    return bool(user.is_authenticated and listing.account_id == user.pk and listing.status != Listing.Status.REMOVED)


def confirm(listing, user):
    """El organizador dice que la ficha está al día (con o sin cambios)."""
    listing.confirmed_at = timezone.now()
    listing.save(update_fields=["confirmed_at", "updated_at"])
    append(action="directory.confirm", actor=user, object_type=listing._meta.label, object_id=str(listing.pk),
           summary=f"El organizador confirmó la ficha «{listing.name}»")
    return listing


def organizer_saved(listing, user, changed):
    """Tras guardar el organizador su ficha: queda confirmada y, si cambió algo, pendiente de auditoría."""
    listing.confirmed_at = timezone.now()
    listing.needs_review = listing.needs_review or bool(changed)
    listing.save(update_fields=["confirmed_at", "needs_review", "updated_at"])
    append(action="directory.organizer_edit", actor=user, object_type=listing._meta.label, object_id=str(listing.pk),
           summary=f"El organizador actualizó la ficha «{listing.name}»: {', '.join(sorted(changed)) or 'sin cambios'}",
           data={"fields": sorted(changed)})
    return listing


# ---------------------------------------------------------------- baja y eliminación
def opt_out(listing):
    if not listing.email_opt_out:
        listing.email_opt_out = True
        listing.save(update_fields=["email_opt_out", "updated_at"])
        append(action="directory.opt_out", object_type=listing._meta.label, object_id=str(listing.pk),
               summary=f"«{listing.name}» pidió no recibir más correos del directorio")
    return listing


def _owns_something(user) -> bool:
    """La cuenta se usa para algo más que la ficha: tiene palomas, palomar o créditos."""
    from loft.models import LoftBird, Season
    from pigeons.models import Pigeon

    return (user.credits > 0 or user.is_staff or Pigeon.objects.filter(owner=user).exists()
            or LoftBird.objects.filter(user=user).exists() or Season.objects.filter(user=user).exists())


def _close_account(user):
    """Borra la cuenta que creó el directorio. Si ya dejó rastro que no se puede borrar (aceptó las políticas),
    se cierra y se le quitan el email y el nombre."""
    try:
        with transaction.atomic():
            user.delete()
        return "deleted"
    except ProtectedError:
        user.email = f"eliminada-{user.pk}@invalid.loftproof"
        user.name, user.loft_name, user.phone = "", "", ""
        user.is_active, user.status, user.marketing_opt_in = False, User.Status.CLOSED, False
        user.set_unusable_password()
        user.save()
        return "closed"


# Lo único que se guarda de una ficha eliminada: el nombre, el país y la web, para no volver a darla de alta ni a
# escribirle. Todo lo demás se borra.
_KEEP = {"id", "kind", "name", "slug", "country", "website", "season", "status", "currency", "language",
         "email_opt_out", "removed_at", "created_at", "updated_at", "region_slug", "city_slug"}


@transaction.atomic
def remove(listing, by=None):
    """Elimina la ficha del directorio y, si la cuenta la creó el directorio y no se usa para nada más, también
    la cuenta. Devuelve qué pasó con la cuenta: «deleted», «closed», «kept» o «none»."""
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    if listing.status == Listing.Status.REMOVED:
        return "none"
    user, created = listing.account, listing.account_created
    name = listing.name
    for field in listing._meta.concrete_fields:
        if field.name in _KEEP or field.primary_key:
            continue
        if field.is_relation:
            setattr(listing, field.attname, None)
        elif field.null:
            setattr(listing, field.name, None)
        elif field.get_internal_type() == "BooleanField":
            setattr(listing, field.name, False)
        else:
            setattr(listing, field.name, "")
    listing.status, listing.removed_at, listing.email_opt_out = Listing.Status.REMOVED, timezone.now(), True
    listing.save()
    listing.events.all().delete()
    listing.audits.all().delete()
    listing.entry_lists.all().delete()  # las listas de inscritos llevan nombres de palomares de terceros
    listing.race_links.all().delete()  # las carreras y sus resultados se quedan, sin la ficha
    for upload in listing.results_uploads.filter(race__isnull=True):  # los archivos sin importar se borran
        upload.file.delete(save=False)
        upload.delete()
    outcome = "none"
    if user is not None:
        other = user.listings.exclude(pk=listing.pk).exists()
        outcome = _close_account(user) if created and not other and not _owns_something(user) else "kept"
    append(action="directory.remove", actor=by, object_type=listing._meta.label, object_id=str(listing.pk),
           summary=f"Se eliminó del directorio la ficha «{name}» a petición del organizador (cuenta: {outcome})")
    return outcome
