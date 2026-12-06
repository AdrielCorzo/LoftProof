import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

# Posiciones del árbol: S = padre, D = madre; SD = madre del padre; hasta 4 generaciones.
POSITIONS = ["S", "D", "SS", "SD", "DS", "DD", "SSS", "SSD", "SDS", "SDD", "DSS", "DSD", "DDS", "DDD"]


def upload_path(instance, filename):
    return f"pedigrees/{timezone.now():%Y/%m}/{instance.public_id}.jpg"


class PedigreeUpload(models.Model):
    class Status(models.TextChoices):
        READ = "read", "Leído, falta revisar"
        VERIFIED = "verified", "Revisado y verificado, falta guardar"
        SAVED = "saved", "Guardado"
        DISCARDED = "discarded", "Descartado"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pedigree_uploads", verbose_name="cuenta"
    )
    created_at = models.DateTimeField("subido", auto_now_add=True, db_index=True)
    photo = models.FileField("foto (reducida y sin metadatos)", upload_to=upload_path, blank=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.READ, db_index=True)
    ai_used = models.BooleanField("leído con IA", default=False)
    ai_model = models.CharField("modelo", max_length=60, blank=True)
    ai_input_tokens = models.PositiveIntegerField("tokens de entrada", default=0)
    ai_output_tokens = models.PositiveIntegerField("tokens de salida", default=0)
    ai_error = models.CharField("error de la IA", max_length=300, blank=True)
    root = models.JSONField("paloma principal", default=dict, blank=True)
    nodes = models.JSONField("antepasados", default=dict, blank=True)
    verification = models.JSONField("resultado de la verificación", default=dict, blank=True)
    attested_at = models.DateTimeField("declaración de veracidad", null=True, blank=True)
    terms_version = models.PositiveSmallIntegerField("versión de Términos", null=True, blank=True)
    saved_pigeon = models.ForeignKey(
        "pigeons.Pigeon", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="paloma guardada"
    )

    class Meta:
        verbose_name = "subida de pedigrí"
        verbose_name_plural = "subidas de pedigrí"
        ordering = ["-created_at"]

    def __str__(self):
        ring = (self.root or {}).get("ring") or "—"
        return f"{ring} · {self.user.display_name}"

    @property
    def has_conflicts(self):
        return any(r.get("status") == "disp" for r in (self.verification or {}).values())


class Dispute(models.Model):
    """Un vínculo de un pedigrí subido que choca con el registro o necesita confirmación."""

    class Kind(models.TextChoices):
        CONFLICT = "disp", _("Conflicto con el registro")
        RING = "ring", _("Anilla dudosa")

    class Status(models.TextChoices):
        OPEN = "open", _("Abierta")
        RESOLVED = "resolved", _("Resuelta")
        REJECTED = "rejected", _("Vínculo rechazado")

    upload = models.ForeignKey(PedigreeUpload, on_delete=models.CASCADE, related_name="disputes", verbose_name="subida")
    pigeon = models.ForeignKey(
        "pigeons.Pigeon", on_delete=models.CASCADE, related_name="disputes", verbose_name="paloma (hija)"
    )
    position = models.CharField("posición", max_length=4)
    declared_ring = models.CharField("anilla declarada", max_length=40)
    kind = models.CharField("tipo", max_length=4, choices=Kind.choices)
    issues = models.JSONField("problemas", default=list)
    notify = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="dispute_notices",
                                    verbose_name="avisar a")
    notify_labels = models.JSONField("palomares avisados", default=list, blank=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField("abierta", auto_now_add=True)
    resolved_at = models.DateTimeField("resuelta", null=True, blank=True)

    class Meta:
        verbose_name = "disputa"
        verbose_name_plural = "disputas"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.pigeon.ring} · {self.position} · {self.get_kind_display()}"
