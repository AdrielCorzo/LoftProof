"""Reglas de los créditos. Todo cambio de saldo pasa por aquí, dentro de una transacción.

- add(): suma (compra, ajuste del administrador, devolución). Con referencia, el mismo pago nunca
  suma dos veces.
- spend(): resta solo si hay saldo; si no, NotEnoughCredits y no cambia nada.
- Ver toda la información de una paloma: 1 crédito, desbloqueada LOOKUP_ACCESS_DAYS días.
  Gratis para el dueño, para quien la tiene o la tuvo en su palomar y para el administrador.
  Si no hay nada más que la ficha básica, no se cobra: se avisa de que no tenemos esa información.
- Al crear la cuenta (al activarla, si se exige el email) se regalan CREDITS_WELCOME créditos.
- Si la cuenta nueva llegó con el código de otro palomero, este recibe CREDITS_REFERRAL créditos en ese
  mismo momento: una vez por cuenta invitada y como mucho REFERRALS_PER_MONTH en 30 días.
- Descargar pedigrí: 3 créditos; durante PEDIGREE_REDOWNLOAD_DAYS se puede volver a bajar gratis.
"""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import User
from ledger.services import append

from .models import CreditTransaction, PedigreeDownload, PigeonAccess


class CreditError(Exception):
    pass


class NoMoreInfo(CreditError):
    """La paloma no tiene nada más que la ficha básica: no se cobra."""

    def __init__(self):
        super().__init__(_("Lo sentimos, no tenemos más información de esta paloma en nuestra base de datos. "
                           "No se cobró nada."))


class NotEnoughCredits(CreditError):
    def __init__(self, needed, balance):
        self.needed, self.balance = needed, balance
        super().__init__(_("Necesitas %(n)s créditos y tienes %(b)s.") % {"n": needed, "b": balance})


def balance(user) -> int:
    return User.objects.filter(pk=user.pk).values_list("credits", flat=True).first() or 0


@transaction.atomic
def add(user, amount: int, kind: str, *, note="", reference="", by=None, pigeon=None) -> CreditTransaction:
    if amount <= 0:
        raise CreditError(_("La cantidad tiene que ser mayor que cero."))
    locked = User.objects.select_for_update().get(pk=user.pk)  # avisos simultáneos del mismo pago esperan aquí
    if reference:
        existing = CreditTransaction.objects.filter(kind=kind, reference=reference).first()
        if existing:
            return existing  # ya se sumó (p. ej. Stripe avisó dos veces del mismo pago)
    locked.credits += amount
    locked.save(update_fields=["credits"])
    try:
        with transaction.atomic():
            tx = CreditTransaction.objects.create(user=locked, amount=amount, balance_after=locked.credits, kind=kind,
                                                  note=note[:300], reference=reference[:120], created_by=by,
                                                  pigeon=pigeon)
    except IntegrityError:
        raise CreditError("Movimiento repetido.")
    user.credits = locked.credits
    if kind in (CreditTransaction.Kind.ADMIN, CreditTransaction.Kind.REFUND, CreditTransaction.Kind.PURCHASE):
        append(action="credits.add", actor=by, actor_label="Sistema", object_type=User._meta.label,
               object_id=str(locked.pk), summary=f"{amount} créditos añadidos a {locked.display_name}: {note[:120]}",
               data={"amount": amount, "balance": locked.credits, "kind": kind})
    return tx


@transaction.atomic
def remove(user, amount: int, *, note: str, by) -> CreditTransaction:
    """Quitar créditos desde el panel (p. ej. un error al sumarlos). No deja el saldo en negativo."""
    if amount <= 0:
        raise CreditError(_("La cantidad tiene que ser mayor que cero."))
    locked = User.objects.select_for_update().get(pk=user.pk)
    if locked.credits < amount:
        raise NotEnoughCredits(amount, locked.credits)
    locked.credits -= amount
    locked.save(update_fields=["credits"])
    tx = CreditTransaction.objects.create(user=locked, amount=-amount, balance_after=locked.credits,
                                          kind=CreditTransaction.Kind.ADMIN, note=note[:300], created_by=by)
    append(action="credits.remove", actor=by, object_type=User._meta.label, object_id=str(locked.pk),
           summary=f"{amount} créditos quitados a {locked.display_name}: {note[:120]}",
           data={"amount": -amount, "balance": locked.credits})
    user.credits = locked.credits
    return tx


@transaction.atomic
def spend(user, amount: int, kind: str, *, note="", pigeon=None, reference="") -> CreditTransaction:
    locked = User.objects.select_for_update().get(pk=user.pk)
    if locked.credits < amount:
        raise NotEnoughCredits(amount, locked.credits)
    locked.credits -= amount
    locked.save(update_fields=["credits"])
    tx = CreditTransaction.objects.create(user=locked, amount=-amount, balance_after=locked.credits, kind=kind,
                                          note=note[:300], pigeon=pigeon, reference=reference[:120])
    user.credits = locked.credits
    return tx


def grant_welcome(user) -> CreditTransaction | None:
    """Los créditos de regalo para probar LoftProof. Una sola vez por cuenta, aunque se llame dos veces."""
    amount = settings.CREDITS_WELCOME
    if amount <= 0:
        return None
    return add(user, amount, CreditTransaction.Kind.BONUS, note="Créditos de bienvenida", reference=f"welcome:{user.pk}")


def grant_referral(user) -> CreditTransaction | None:
    """Los créditos para quien invitó a esta cuenta. Se llama junto con grant_welcome()."""
    inviter = user.referred_by
    amount = settings.CREDITS_REFERRAL
    if amount <= 0 or inviter is None or inviter.pk == user.pk:
        return None
    if not inviter.is_active or inviter.status != User.Status.ACTIVE:
        return None
    since = timezone.now() - timedelta(days=30)
    recent = CreditTransaction.objects.filter(user=inviter, kind=CreditTransaction.Kind.REFERRAL,
                                              created_at__gte=since).count()
    if recent >= settings.REFERRALS_PER_MONTH:
        return None
    tx = add(inviter, amount, CreditTransaction.Kind.REFERRAL, note=f"Invitaste a {user.public_name}"[:300],
             reference=f"referral:{user.pk}")
    append(action="credits.referral", actor_label="Sistema", object_type=User._meta.label, object_id=str(inviter.pk),
           summary=f"{amount} créditos para {inviter.display_name} por invitar a {user.display_name}",
           data={"amount": amount, "invited": user.pk})
    from notify import emails
    from notify.services import notify

    notify(inviter, lambda: emails.referral(amount, user.public_name), url="/cuenta/creditos/", email=True,
           button=emails.BUTTON_CREDITS)
    return tx


# ---------------------------------------------------------------- ver toda la información
def has_more_info(pigeon) -> bool:
    """¿Hay algo más que la ficha básica? Padres, hijos o resultados (los demás parientes salen de ahí)."""
    if pigeon.sire_id or pigeon.dam_id or pigeon.score_results or pigeon.score_relatives:
        return True
    from django.db.models import Q

    from loft.profile import allowed_results
    from pigeons.models import Pigeon

    return (allowed_results(pigeon.results.all()).exists()
            or Pigeon.objects.filter(Q(sire_id=pigeon.pk) | Q(dam_id=pigeon.pk)).exists())


def is_free_for(user, pigeon) -> bool:
    """El dueño, quien la tiene o tuvo en su palomar y el administrador no pagan. El organizador de un one loft o
    club Partner tampoco, con las palomas que corrieron en sus carreras."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or pigeon.owner_id == user.pk:
        return True
    from directory.races import partner_flew
    from loft.models import LoftBird

    return LoftBird.objects.filter(user=user, pigeon=pigeon).exists() or partner_flew(user, pigeon)


def access_until(user, pigeon):
    if not user or not user.is_authenticated:
        return None
    return (PigeonAccess.objects.filter(user=user, pigeon=pigeon, expires_at__gt=timezone.now())
            .order_by("-expires_at").values_list("expires_at", flat=True).first())


def can_see_full(user, pigeon) -> bool:
    return is_free_for(user, pigeon) or access_until(user, pigeon) is not None


@transaction.atomic
def unlock(user, pigeon) -> PigeonAccess | None:
    """Cobra 1 crédito y desbloquea la paloma. Si ya estaba desbloqueada o es gratis, no cobra."""
    if is_free_for(user, pigeon):
        return None
    if not has_more_info(pigeon):
        raise NoMoreInfo()
    User.objects.select_for_update().get(pk=user.pk)  # dos clics seguidos no cobran dos veces
    current = PigeonAccess.objects.filter(user=user, pigeon=pigeon, expires_at__gt=timezone.now()).first()
    if current:
        return current
    spend(user, settings.CREDITS_LOOKUP, CreditTransaction.Kind.LOOKUP, note=pigeon.ring, pigeon=pigeon)
    return PigeonAccess.objects.create(user=user, pigeon=pigeon,
                                       expires_at=timezone.now() + timedelta(days=settings.LOOKUP_ACCESS_DAYS))


# ---------------------------------------------------------------- descargar pedigrí
def recent_download(user, pigeon):
    """La última descarga PAGADA dentro del plazo: volver a bajarla es gratis (no encadena plazos)."""
    since = timezone.now() - timedelta(days=settings.PEDIGREE_REDOWNLOAD_DAYS)
    return (PedigreeDownload.objects.filter(user=user, pigeon=pigeon, created_at__gte=since, charged__gt=0)
            .order_by("-created_at").first())


def free_redownload_until(user, pigeon):
    last = recent_download(user, pigeon) if user and user.is_authenticated else None
    return last.created_at + timedelta(days=settings.PEDIGREE_REDOWNLOAD_DAYS) if last else None


def pedigree_price(user, pigeon) -> int:
    """0 si es el administrador o si ya lo descargó hace poco; si no, el precio del pedigrí."""
    if user.is_superuser or recent_download(user, pigeon):
        return 0
    return settings.CREDITS_PEDIGREE


@transaction.atomic
def charge_pedigree(user, pigeon, download: PedigreeDownload) -> int:
    User.objects.select_for_update().get(pk=user.pk)
    price = pedigree_price(user, pigeon)
    download.charged = price
    download.save()
    if price:
        spend(user, price, CreditTransaction.Kind.PEDIGREE, note=f"{pigeon.ring} · {download.code}", pigeon=pigeon,
              reference=download.code)
    return price
