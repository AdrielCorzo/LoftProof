from django.contrib.postgres.indexes import GinIndex, OpClass
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Upper


class Race(models.Model):
    class Tier(models.TextChoices):
        FINAL = "final", "Final de derby"
        NATIONAL = "national", "Nacional"
        HOTSPOT = "hotspot", "Hot spot"
        CLUB = "club", "Club"

    class Permission(models.TextChoices):
        ALLOWED = "allowed", "Permite importar"
        AGREEMENT = "agreement", "Acuerdo de datos"
        ORGANIZER = "organizer", "Sube el organizador"
        NOT_ALLOWED = "not_allowed", "No lo permite"

    class SourceStatus(models.TextChoices):
        IMPORTED = "imported", "Importada"
        REVIEW = "review", "En revisión"
        QUEUED = "queued", "En cola"
        EXCLUDED = "excluded", "Excluida"

    name = models.CharField("nombre", max_length=200)
    name_en = models.CharField("nombre en inglés", max_length=200, blank=True)
    date = models.DateField("fecha", db_index=True)
    country = models.CharField("país", max_length=2, db_index=True)
    tier = models.CharField("tipo", max_length=10, choices=Tier.choices, default=Tier.CLUB)
    field_size = models.PositiveIntegerField("palomas en la carrera")
    permission = models.CharField(
        "permiso de la fuente", max_length=12, choices=Permission.choices, default=Permission.ORGANIZER, db_index=True
    )
    source_status = models.CharField(
        "estado de la importación", max_length=10, choices=SourceStatus.choices, default=SourceStatus.QUEUED,
        db_index=True,
    )
    source_url = models.URLField("página de resultados", blank=True)
    organizer = models.CharField("organizador", max_length=160, blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)
    updated_at = models.DateTimeField("modificada", auto_now=True)

    class Meta:
        verbose_name = "carrera"
        verbose_name_plural = "carreras"
        ordering = ["-date", "name"]
        indexes = [GinIndex(OpClass(Upper("name"), name="gin_trgm_ops"), name="race_name_trgm")]
        constraints = [models.CheckConstraint(condition=models.Q(field_size__gte=1), name="race_field_size_positive")]

    def __str__(self):
        return f"{self.name} ({self.date:%Y-%m-%d})"

    @property
    def counts_for_score(self):
        """Solo cuentan carreras de fuentes permitidas y no excluidas (Fuentes de datos, apartado 2)."""
        return self.permission != self.Permission.NOT_ALLOWED and self.source_status != self.SourceStatus.EXCLUDED

    def save(self, *args, **kwargs):
        self.country = (self.country or "").strip().upper()
        super().save(*args, **kwargs)


class Result(models.Model):
    race = models.ForeignKey(Race, on_delete=models.CASCADE, related_name="results", verbose_name="carrera")
    pigeon = models.ForeignKey(
        "pigeons.Pigeon", on_delete=models.CASCADE, related_name="results", verbose_name="paloma"
    )
    rank = models.PositiveIntegerField("puesto", null=True, blank=True, help_text="Vacío si la paloma se perdió.")
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        verbose_name = "resultado"
        verbose_name_plural = "resultados"
        ordering = ["race", "rank"]
        constraints = [
            models.UniqueConstraint(fields=["race", "pigeon"], name="unique_result_per_race"),
            models.CheckConstraint(condition=models.Q(rank__isnull=True) | models.Q(rank__gte=1), name="result_rank_positive"),
        ]

    def __str__(self):
        return f"{self.pigeon_id} · {self.rank or 'perdida'} en {self.race_id}"

    def clean(self):
        if self.rank and self.race_id and self.rank > self.race.field_size:
            raise ValidationError({"rank": f"El puesto no puede superar las {self.race.field_size} palomas de la carrera."})
