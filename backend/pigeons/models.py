from django.conf import settings
from django.contrib.postgres.indexes import GinIndex, OpClass
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Upper
from django.utils.translation import gettext_lazy as _

from .rings import format_ring, normalize_ring, ring_country_year


class Pigeon(models.Model):
    class Sex(models.TextChoices):
        MALE = "M", _("Macho")
        FEMALE = "H", _("Hembra")

    class LinkStatus(models.TextChoices):
        VERIFIED = "verified", _("Verificada")
        PENDING = "pending", _("Sin prueba todavía")
        DISPUTED = "disputed", _("En disputa")
        REJECTED = "rejected", _("Vínculo rechazado")

    ring = models.CharField("anilla", max_length=40, unique=True, help_text="Formato LoftProof: PAÍS-AA-NÚMERO.")
    ring_raw = models.CharField("anilla tal como se declaró", max_length=60, blank=True)
    name = models.CharField("nombre", max_length=120, blank=True)
    sex = models.CharField("sexo", max_length=1, choices=Sex.choices, blank=True)
    year = models.PositiveSmallIntegerField("año", null=True, blank=True, db_index=True)
    country = models.CharField("país", max_length=2, blank=True, db_index=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pigeons",
        verbose_name="dueño (cuenta)",
    )
    owner_label = models.CharField(
        "palomar", max_length=120, blank=True, db_index=True,
        help_text="Nombre del palomar. Si la paloma tiene dueño con cuenta y se deja vacío, se copia de su cuenta.",
    )
    sire = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children_as_sire", verbose_name="padre"
    )
    dam = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children_as_dam", verbose_name="madre"
    )
    link_status = models.CharField(
        "estado del vínculo con los padres", max_length=10, choices=LinkStatus.choices,
        default=LinkStatus.PENDING, db_index=True,
    )
    score = models.FloatField("puntuación familiar", default=50.0, db_index=True)
    score_confidence = models.FloatField("confianza de la puntuación", default=0.0)
    score_updated_at = models.DateTimeField("puntuación calculada", null=True, blank=True)
    attested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="attested_pigeons", verbose_name="declaró veracidad",
    )
    attested_at = models.DateTimeField("fecha de la declaración", null=True, blank=True)
    attested_terms_version = models.PositiveSmallIntegerField("versión de Términos aceptada", null=True, blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)
    updated_at = models.DateTimeField("modificada", auto_now=True)

    class Meta:
        verbose_name = "paloma"
        verbose_name_plural = "palomas"
        ordering = ["ring"]
        indexes = [
            # Búsquedas «contiene» rápidas por anilla y nombre con millones de filas.
            GinIndex(OpClass(Upper("ring"), name="gin_trgm_ops"), name="pigeon_ring_trgm"),
            GinIndex(OpClass(Upper("name"), name="gin_trgm_ops"), name="pigeon_name_trgm"),
            GinIndex(OpClass(Upper("owner_label"), name="gin_trgm_ops"), name="pigeon_owner_trgm"),
        ]

    def __str__(self):
        return f"{self.ring} {self.name}".strip()

    @property
    def owner_display(self):
        if self.owner_id:
            return self.owner.display_name
        return self.owner_label or "—"

    def clean(self):
        errors = {}
        for field, parent, expected_sex, label in (
            ("sire", self.sire, self.Sex.MALE, "El padre"),
            ("dam", self.dam, self.Sex.FEMALE, "La madre"),
        ):
            if parent is None:
                continue
            if self.pk and parent.pk == self.pk:
                errors[field] = f"{label} no puede ser la misma paloma."
            elif parent.sex and parent.sex != expected_sex:
                errors[field] = f"{label} está registrado como {parent.get_sex_display().lower()}."
            elif parent.year and self.year and parent.year >= self.year:
                errors[field] = f"{label} ({parent.year}) tiene que ser anterior a la paloma ({self.year})."
        if self.sire_id and self.dam_id and self.sire_id == self.dam_id:
            errors["dam"] = "El padre y la madre no pueden ser la misma paloma."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.ring:
            result = normalize_ring(self.ring)
            if not self.ring_raw and result.ring != format_ring(self.ring):
                self.ring_raw = str(self.ring).strip()
            self.ring = result.ring if result.ok else format_ring(self.ring)
            parsed = ring_country_year(self.ring)
            if parsed:
                self.country = self.country or parsed[0]
                self.year = self.year or parsed[1]
        if self.owner_id and not self.owner_label:
            self.owner_label = self.owner.display_name
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "ring" in update_fields:
            kwargs["update_fields"] = list(set(update_fields) | {"ring_raw", "country", "year"})
        super().save(*args, **kwargs)


class BreedingDeclaration(models.Model):
    """Lo que declara el dueño de una pareja: «esta temporada estos padres tuvieron estos pichones».

    Es la evidencia principal para verificar sola la filiación que declara otro criador."""

    breeder = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="breeding_declarations", verbose_name="criador"
    )
    season = models.PositiveSmallIntegerField("temporada", db_index=True)
    sire = models.ForeignKey(Pigeon, on_delete=models.PROTECT, related_name="declared_as_sire", verbose_name="padre")
    dam = models.ForeignKey(Pigeon, on_delete=models.PROTECT, related_name="declared_as_dam", verbose_name="madre")
    created_at = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        verbose_name = "declaración de pichones"
        verbose_name_plural = "declaraciones de pichones"
        ordering = ["-season", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["breeder", "season", "sire", "dam"], name="unique_breeding_declaration"),
        ]

    def __str__(self):
        return f"{self.season}: {self.sire.ring} × {self.dam.ring}"


class DeclaredYoungster(models.Model):
    declaration = models.ForeignKey(
        BreedingDeclaration, on_delete=models.CASCADE, related_name="youngsters", verbose_name="declaración"
    )
    ring = models.CharField("anilla del pichón", max_length=40, db_index=True)

    class Meta:
        verbose_name = "pichón declarado"
        verbose_name_plural = "pichones declarados"
        constraints = [
            models.UniqueConstraint(fields=["declaration", "ring"], name="unique_declared_youngster"),
        ]

    def __str__(self):
        return self.ring

    def save(self, *args, **kwargs):
        result = normalize_ring(self.ring)
        self.ring = result.ring if result.ok else format_ring(self.ring)
        super().save(*args, **kwargs)
