"""Compra de créditos con Stripe Checkout.

LoftProof nunca ve ni guarda la tarjeta: el pago se hace en la página de Stripe.
1. start_checkout(): crea la sesión de pago en Stripe y una Purchase pendiente con su id.
2. Stripe avisa a /pagos/stripe/webhook/ (checkout.session.completed). Se comprueba la firma, el importe
   y la moneda, y se suman los créditos UNA sola vez (la referencia es el id de la sesión).
3. Al volver de Stripe, credits_return() comprueba la sesión por si el aviso todavía no llegó.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from notify import emails
from notify.services import notify

from .models import CreditTransaction, Purchase
from .services import add

log = logging.getLogger("loftproof.payments")


class PaymentError(Exception):
    pass


class BadSignature(PaymentError):
    pass


def _stripe():
    import stripe

    stripe.api_key = settings.STRIPE_SECRET_KEY
    stripe.max_network_retries = 2
    return stripe


def start_checkout(request, user, credits: int) -> str:
    if credits not in settings.CREDIT_PACKS:
        raise PaymentError("paquete no válido")
    amount = credits * settings.CREDIT_PRICE_CENTS
    stripe = _stripe()
    back = request.build_absolute_uri(reverse("web:credits_return"))
    try:
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{
                "quantity": 1,
                "price_data": {
                    "currency": "usd",
                    "unit_amount": amount,
                    "product_data": {"name": f"LoftProof · {credits} créditos / credits"},
                },
            }],
            customer_email=user.email,
            client_reference_id=str(user.pk),
            metadata={"user_id": str(user.pk), "credits": str(credits)},
            success_url=back + "?session_id={CHECKOUT_SESSION_ID}",
            cancel_url=request.build_absolute_uri(reverse("web:credits")) + "?pago=cancelado",
        )
    except Exception as exc:  # error de red o de Stripe: se informa sin cobrar nada
        log.warning("Stripe no creó la sesión: %s", exc)
        raise PaymentError(str(exc)) from exc
    Purchase.objects.create(user=user, credits=credits, amount_cents=amount, stripe_session=session["id"])
    return session["url"]


def _plain(obj) -> dict:
    """Los objetos de Stripe no son dict: .get() falla. Se convierten antes de leerlos."""
    return obj.to_dict() if hasattr(obj, "to_dict") else dict(obj)


def fulfill(session) -> Purchase | None:
    """Suma los créditos de una sesión pagada. Repetirla no suma dos veces."""
    session = _plain(session)
    session_id = session.get("id") or ""
    if session.get("payment_status") != "paid":
        return None
    with transaction.atomic():
        purchase = Purchase.objects.select_for_update().filter(stripe_session=session_id).first()
        if purchase is None:
            log.warning("Pago de Stripe sin compra en LoftProof: %s", session_id)
            return None
        if purchase.status == Purchase.Status.PAID:
            return purchase
        if session.get("amount_total") != purchase.amount_cents or (session.get("currency") or "").lower() != "usd":
            log.error("Importe distinto en la sesión %s: %s %s", session_id, session.get("amount_total"),
                      session.get("currency"))
            return None
        add(purchase.user, purchase.credits, CreditTransaction.Kind.PURCHASE, reference=session_id,
            note=f"Compra con tarjeta · {purchase.credits} créditos · ${purchase.amount_cents / 100:.2f}")
        purchase.status = Purchase.Status.PAID
        purchase.paid_at = timezone.now()
        purchase.save(update_fields=["status", "paid_at"])
    buyer = purchase.user
    notify(buyer, lambda: emails.purchase_paid(purchase.credits, f"${purchase.amount_cents / 100:.2f}", buyer.credits),
           url="/cuenta/creditos/", email=True, button=emails.BUTTON_CREDITS)
    return purchase


def fulfill_session_id(session_id: str) -> Purchase | None:
    try:
        session = _stripe().checkout.Session.retrieve(session_id)
    except Exception as exc:
        raise PaymentError(str(exc)) from exc
    return fulfill(session)


def handle_webhook(payload: bytes, signature: str) -> None:
    stripe = _stripe()
    try:
        event = stripe.Webhook.construct_event(payload, signature, settings.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.SignatureVerificationError) as exc:
        raise BadSignature(str(exc)) from exc
    event = _plain(event)
    kind = event.get("type")
    session = event.get("data", {}).get("object") or {}
    if kind in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        fulfill(session)
    elif kind == "checkout.session.expired":
        Purchase.objects.filter(stripe_session=session.get("id") or "", status=Purchase.Status.PENDING) \
            .update(status=Purchase.Status.EXPIRED)
