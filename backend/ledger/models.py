from django.conf import settings
from django.db import models
from django.utils import timezone

GENESIS_HASH = "0" * 64
REDACTED = "[anonimizado]"


class LedgerEntry(models.Model):
    """Entrada del registro encadenado.

    Cada entrada guarda la huella (SHA-256) de su contenido y la huella de la anterior.
    Si alguien cambia una entrada antigua, la cadena deja de cuadrar y `verificar_registro`
    lo detecta. Además, la base de datos impide borrar o editar entradas (trigger
    `ledger_guard`); lo único permitido es anonimizar los datos personales de una entrada,
    que conserva su huella para que la cadena siga verificándose.
    """

    created_at = models.DateTimeField("fecha", default=timezone.now, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_entries",
        verbose_name="cuenta",
    )
    actor_label = models.CharField("quién", max_length=160)
    action = models.CharField("acción", max_length=40, db_index=True)
    object_type = models.CharField("tipo de objeto", max_length=60, blank=True)
    object_id = models.CharField("id del objeto", max_length=64, blank=True)
    summary = models.TextField("resumen")
    data = models.JSONField("datos", default=dict, blank=True)
    payload_hash = models.CharField("huella del contenido", max_length=64)
    prev_hash = models.CharField("huella anterior", max_length=64)
    hash = models.CharField("huella", max_length=64, unique=True)
    redacted = models.BooleanField("anonimizada", default=False)

    class Meta:
        verbose_name = "entrada del registro"
        verbose_name_plural = "registro encadenado"
        ordering = ["-id"]
        indexes = [models.Index(fields=["object_type", "object_id"], name="ledger_object_idx")]

    def __str__(self):
        return f"#{self.pk} · {self.action}"

    def save(self, *args, **kwargs):
        if self.pk and not kwargs.pop("_allow_redaction", False):
            raise ValueError("Las entradas del registro no se pueden modificar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Las entradas del registro no se pueden borrar.")
