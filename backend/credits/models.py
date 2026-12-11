"""Créditos: 1 crédito = 1 dólar. Se compran con tarjeta (Stripe) o los añade el administrador.

- El saldo está en accounts.User.credits y SOLO cambia con services.add / services.spend, que dejan
  un movimiento (CreditTransaction) por cada cambio. El saldo nunca puede quedar en negativo.
- PigeonAccess: «ver toda la información» de una paloma, pagado; dura LOOKUP_ACCESS_DAYS.
- PedigreeDownload: cada pedigrí descargado, con su código de verificación público.
- Purchase: cada pago con Stripe; el mismo pago nunca suma créditos dos veces.
"""
import secrets

from django.conf import settings
from django.db import models


class CreditTransaction(models.Model):
    class Kind(models.TextChoices):
        PURCHASE = "purchase", "Compra"
        ADMIN = "admin", "Ajuste del administrador"
        LOOKUP = "lookup", "Ver toda la información de una paloma"
        PEDIGREE = "pedigree", "Descargar pedigrí"
        REFUND = "refund", "Devolución"
        BONUS = "bonus", "Créditos de bienvenida"
        REFERRAL = "referral", "Invitación"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="credit_transactions",
                             verbose_name="cuenta")
    amount = models.IntegerField("créditos", help_text="Positivo suma, negativo resta.")
    balance_after = models.PositiveIntegerField("saldo después")
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices, db_index=True)
    note = models.CharField("motivo o detalle", max_length=300, blank=True)
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                               verbose_name="paloma")
    reference = models.CharField("referencia", max_length=120, blank=True, db_index=True,
                                 help_text="Pago de Stripe, descarga… (para no repetir el mismo movimiento).")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", verbose_name="hecho por")
    created_at = models.DateTimeField("fecha", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "movimiento de créditos"
        verbose_name_plural = "movimientos de créditos"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=~models.Q(amount=0), name="credit_amount_not_zero"),
            models.UniqueConstraint(fields=["kind", "reference"], condition=~models.Q(reference=""),
                                    name="unique_credit_reference"),
        ]

    def __str__(self):
        return f"{self.amount:+d} · {self.user_id} · {self.get_kind_display()}"


class ManualAdjustment(CreditTransaction):
    """Los mismos movimientos, pero solo los que hizo el administrador a mano: es la lista
    «a quién se le pusieron créditos, cuántos, cuándo, por qué y quién lo hizo»."""

    class Meta:
        proxy = True
        verbose_name = "crédito puesto a mano"
        verbose_name_plural = "créditos puestos a mano"


class PigeonAccess(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pigeon_accesses",
                             verbose_name="cuenta")
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.CASCADE, related_name="paid_accesses",
                               verbose_name="paloma")
    expires_at = models.DateTimeField("hasta", db_index=True)
    created_at = models.DateTimeField("pagado", auto_now_add=True)

    class Meta:
        verbose_name = "información desbloqueada"
        verbose_name_plural = "informaciones desbloqueadas"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "pigeon", "expires_at"], name="access_user_pigeon")]

    def __str__(self):
        return f"{self.pigeon_id} · {self.user_id}"


def _code():
    return secrets.token_hex(6).upper()  # 12 caracteres: «3F9A…»


class PedigreeDownload(models.Model):
    code = models.CharField("código de verificación", max_length=16, unique=True, default=_code)
    # Si se borra la cuenta o la paloma, la copia de lo impreso se queda: el código sigue comprobándose.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                             related_name="pedigree_downloads", verbose_name="cuenta")
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.SET_NULL, null=True,
                               related_name="pedigree_downloads", verbose_name="paloma")
    language = models.CharField("idioma", max_length=2, default="es")
    snapshot = models.JSONField("datos del pedigrí", default=dict,
                                help_text="Lo que se imprimió, para poder comprobar más tarde que no se alteró.")
    fingerprint = models.CharField("huella (SHA-256)", max_length=64)
    charged = models.PositiveSmallIntegerField("créditos cobrados", default=0,
                                               help_text="0 = descarga gratis (administrador o repetida en el plazo).")
    created_at = models.DateTimeField("descargado", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "pedigrí descargado"
        verbose_name_plural = "pedigríes descargados"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code} · {self.pigeon_id}"


class Purchase(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente de pago"
        PAID = "paid", "Pagada"
        EXPIRED = "expired", "Caducada"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="purchases",
                             verbose_name="cuenta")
    credits = models.PositiveIntegerField("créditos")
    amount_cents = models.PositiveIntegerField("importe (centavos de USD)")
    stripe_session = models.CharField("sesión de Stripe", max_length=255, unique=True)
    status = models.CharField("estado", max_length=8, choices=Status.choices, default=Status.PENDING, db_index=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)
    paid_at = models.DateTimeField("pagada", null=True, blank=True)

    class Meta:
        verbose_name = "compra de créditos"
        verbose_name_plural = "compras de créditos"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.credits} créditos · {self.user_id} · {self.status}"
