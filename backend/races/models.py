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
    distance_km = models.DecimalField("distancia (km)", max_digits=7, decimal_places=1, null=True, blank=True)
    permission = models.CharField(
        "permiso de la fuente", max_length=12, choices=Permission.choices, default=Permission.ORGANIZER, db_index=True
    )
    source_status = models.CharField(
        "estado de la importación", max_length=10, choices=SourceStatus.choices, default=SourceStatus.QUEUED,
        db_index=True,
    )
    source_url = models.URLField("página de resultados", blank=True)
    organizer = models.CharField("organizador", max_length=160, blank=True)
    source = models.ForeignKey("ResultSource", on_delete=models.SET_NULL, null=True, blank=True, related_name="races",
                               verbose_name="fuente de resultados")
    duplicate_of = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="duplicates",
        verbose_name="duplicada de",
        help_text="La misma carrera importada de otra web. Se guarda excluida: solo cuenta la original (races/duplicates.py).")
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
    inferred = models.BooleanField(
        "perdida deducida", default=False,
        help_text="La web solo publica las que llegaron: corrió la carrera anterior del derby y no volvió a aparecer "
                  "(races/lost.py).")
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


class ResultSource(models.Model):
    """Una web de resultados que LoftProof puede leer. Empieza desactivada: se activa al confirmar el permiso."""

    class Adapter(models.TextChoices):
        HTML_TABLE = "html_table", "Tabla en una página web"
        CSV = "csv", "Archivo CSV"

    name = models.CharField("nombre", max_length=160)
    base_url = models.URLField("web", help_text="Solo se leen páginas de este mismo dominio.")
    permission = models.CharField("permiso", max_length=12, choices=Race.Permission.choices,
                                  default=Race.Permission.NOT_ALLOWED,
                                  help_text="Con «No lo permite» no se importa nada (Fuentes de datos, apartado 2).")
    permission_note = models.TextField("de dónde sale el permiso", blank=True,
                                       help_text="Enlace a los términos de la web, email del organizador, acuerdo…")
    adapter = models.CharField("formato", max_length=12, choices=Adapter.choices, default=Adapter.HTML_TABLE)
    config = models.JSONField(
        "columnas", default=dict, blank=True,
        help_text='Opcional. Si no se indica, se detectan solas. Ejemplo: {"table": 0, "columns": '
                  '{"rank": 0, "loft": 1, "ring": 3, "name": 4}}',
    )
    enabled = models.BooleanField("activa", default=False)
    robots_allowed = models.BooleanField("robots.txt lo permite", null=True, blank=True)
    robots_checked_at = models.DateTimeField("robots.txt revisado", null=True, blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "fuente de resultados"
        verbose_name_plural = "fuentes de resultados"
        ordering = ["name"]

    def __str__(self):
        return self.name


class ImportJob(models.Model):
    """Una página de resultados para importar. Se crea en el panel y la procesa el temporizador."""

    class Status(models.TextChoices):
        QUEUED = "queued", "En cola"
        RUNNING = "running", "Importando"
        DONE = "done", "Importada"
        FAILED = "failed", "Error"
        BLOCKED = "blocked", "Bloqueada (permiso o robots.txt)"

    source = models.ForeignKey(ResultSource, on_delete=models.PROTECT, related_name="jobs", verbose_name="fuente")
    url = models.URLField("página de resultados", max_length=500)
    race_name = models.CharField("nombre de la carrera", max_length=200)
    race_date = models.DateField("fecha de la carrera")
    tier = models.CharField("tipo", max_length=10, choices=Race.Tier.choices, default=Race.Tier.CLUB)
    country = models.CharField("país", max_length=2)
    distance_km = models.DecimalField("distancia (km)", max_digits=7, decimal_places=1, null=True, blank=True)
    field_size = models.PositiveIntegerField("palomas en la carrera", null=True, blank=True,
                                             help_text="Vacío: el número de filas leídas.")
    organizer = models.CharField("organizador", max_length=160, blank=True)
    status = models.CharField("estado", max_length=8, choices=Status.choices, default=Status.QUEUED, db_index=True)
    force = models.BooleanField(
        "reimportar aunque esté cerrada", default=False,
        help_text="Los resultados se actualizan hasta 5 días después de la carrera; luego quedan cerrados salvo esto.")
    stats = models.JSONField("resumen", default=dict, blank=True)
    error = models.CharField("error", max_length=500, blank=True)
    race = models.ForeignKey(Race, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                             verbose_name="carrera creada")
    created_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                   verbose_name="creada por")
    created_at = models.DateTimeField("creada", auto_now_add=True)
    started_at = models.DateTimeField("empezó", null=True, blank=True)
    finished_at = models.DateTimeField("terminó", null=True, blank=True)

    class Meta:
        verbose_name = "importación de resultados"
        verbose_name_plural = "importaciones de resultados"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.race_name} ({self.race_date:%Y-%m-%d})"

    def save(self, *args, **kwargs):
        self.country = (self.country or "").strip().upper()
        super().save(*args, **kwargs)
