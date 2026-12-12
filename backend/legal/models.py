import hashlib
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

PLACEHOLDER = re.compile(r"\[[^\]\n]{3,}\]")


class PolicyVersion(models.Model):
    """Una versión de una política. Una vez publicada no se modifica: los cambios son versiones nuevas."""

    class Kind(models.TextChoices):
        TERMS = "terms", "Términos de uso"
        PRIVACY = "privacy", "Política de privacidad"
        SOURCES = "sources", "Fuentes de datos y verificación"
        ORGANIZERS = "organizers", "Normas para one loft y clubes"

    # Las que acepta toda cuenta. Las normas de organizadores solo las acepta quien gestiona una ficha del
    # directorio, al elegir su contraseña: a un criador nunca se le piden.
    GENERAL = ("terms", "privacy", "sources")

    kind = models.CharField("política", max_length=10, choices=Kind.choices)
    version = models.PositiveSmallIntegerField("versión")
    title_es = models.CharField("título (ES)", max_length=160)
    title_en = models.CharField("título (EN)", max_length=160)
    body_es = models.TextField("texto (ES)", help_text="«## » crea un título de sección y «- » una viñeta.")
    body_en = models.TextField("texto (EN)")
    change_note_es = models.CharField("qué cambió (ES)", max_length=300, blank=True)
    change_note_en = models.CharField("qué cambió (EN)", max_length=300, blank=True)
    effective_date = models.DateField("vigente desde")
    requires_acceptance = models.BooleanField(
        "pedir nueva aceptación", default=True,
        help_text="Cambio importante: los usuarios deben aceptarla antes de seguir subiendo información.",
    )
    published_at = models.DateTimeField("publicada", null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+",
        verbose_name="publicada por",
    )
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "versión de política"
        verbose_name_plural = "versiones de políticas"
        ordering = ["kind", "-version"]
        constraints = [models.UniqueConstraint(fields=["kind", "version"], name="unique_policy_version")]

    def __str__(self):
        return f"{self.get_kind_display()} v{self.version}"

    @property
    def is_published(self):
        return self.published_at is not None

    @property
    def text_hash(self):
        raw = "\n␞\n".join([self.title_es, self.body_es, self.title_en, self.body_en])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def placeholders(self):
        found = PLACEHOLDER.findall(f"{self.title_es}\n{self.body_es}\n{self.title_en}\n{self.body_en}")
        return sorted(set(found))

    def clean(self):
        if self.pk:
            stored = PolicyVersion.objects.filter(pk=self.pk).values("published_at").first()
            if stored and stored["published_at"]:
                raise ValidationError("Esta versión ya está publicada y no se puede cambiar. Crea una versión nueva.")

    def save(self, *args, **kwargs):
        if self.pk and not kwargs.pop("_publishing", False):
            stored = PolicyVersion.objects.filter(pk=self.pk).values("published_at").first()
            if stored and stored["published_at"]:
                raise ValidationError("Esta versión ya está publicada y no se puede cambiar.")
        super().save(*args, **kwargs)

    @classmethod
    def current(cls, kind):
        return cls.objects.filter(kind=kind, published_at__isnull=False).order_by("-version").first()


class PolicyAcceptance(models.Model):
    """Prueba de que una cuenta aceptó (o leyó) una versión concreta: fecha, IP y huella del texto."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="policy_acceptances", verbose_name="cuenta"
    )
    policy = models.ForeignKey(PolicyVersion, on_delete=models.PROTECT, related_name="acceptances", verbose_name="versión")
    accepted_at = models.DateTimeField("fecha", auto_now_add=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    user_agent = models.CharField("navegador", max_length=300, blank=True)
    text_hash = models.CharField("huella del texto aceptado", max_length=64)

    class Meta:
        verbose_name = "aceptación"
        verbose_name_plural = "aceptaciones"
        ordering = ["-accepted_at"]
        constraints = [models.UniqueConstraint(fields=["user", "policy"], name="unique_policy_acceptance")]

    def __str__(self):
        return f"{self.user} · {self.policy}"
