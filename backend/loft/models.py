"""El palomar de cada criador, organizado por años.

- Season: un año del palomar (2025, 2026…).
- LoftBird: «esta paloma es o fue mía». Sirve para buscar todas las palomas que tuvo el criador
  y guarda su situación (en el palomar, vendida, regalada, perdida, muerta).
- SeasonBird: la paloma en ese año y en qué apartado está (del palomar, pichón u otra).
- Pair: pareja numerada del año, con la región donde vuelan sus pichones (EE. UU., por ahora). Si el
  criador es dueño de los dos, se convierte en una declaración de pichones (pigeons.BreedingDeclaration),
  que es prueba para verificar filiaciones. Para el ranking de la región solo cuentan los pichones
  declarados antes de que empiece allí la temporada de pichones (SeasonBird.declared_at).
  Puede tener una foto de la paloma (privada) que sale en el pedigrí en PDF que descargue esa cuenta.
- RingSeries: series de anillas que compró el criador ese año. Si declara casi todas (panel), el año
  tiene «palomar completo» y sus parejas salen en el ranking principal.
- PigeonNote: notas privadas del criador sobre una de sus palomas, con categoría.
- RecordUpload: foto de registros del palomar leída con IA, pendiente de revisar.
- OwnershipClaim: pedido para figurar como dueño de una paloma importada de resultados
  cuyo palomar no coincide con el de la cuenta. Lo decide un administrador.
"""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Season(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seasons",
                             verbose_name="cuenta")
    year = models.PositiveSmallIntegerField("año")
    ring_total = models.PositiveIntegerField("anillas compradas", default=0)
    ring_declared = models.PositiveIntegerField("anillas declaradas como pichones", default=0)
    ring_coverage = models.FloatField("fracción declarada", null=True, blank=True,
                                      help_text="Vacío = el criador no dio sus series de anillas.")
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        verbose_name = "año del palomar"
        verbose_name_plural = "años del palomar"
        ordering = ["-year"]
        constraints = [models.UniqueConstraint(fields=["user", "year"], name="unique_season_per_user")]

    def __str__(self):
        return f"{self.year} · {self.user.display_name}"

    def is_complete(self, threshold: float) -> bool:
        return self.ring_coverage is not None and self.ring_coverage >= threshold - 1e-9


def bird_photo_path(instance, filename):
    return f"loft-birds/{timezone.now():%Y/%m}/{uuid.uuid4()}.jpg"


class LoftBird(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", _("En el palomar")
        SOLD = "sold", _("Vendida")
        GIFTED = "gifted", _("Regalada")
        LOST = "lost", _("Perdida")
        DEAD = "dead", _("Muerta")

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="loft_birds",
                             verbose_name="cuenta")
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.CASCADE, related_name="loft_records",
                               verbose_name="paloma")
    status = models.CharField("situación", max_length=8, choices=Status.choices, default=Status.ACTIVE)
    status_at = models.DateField("desde", null=True, blank=True)
    photo = models.FileField("foto de la paloma (reducida y sin metadatos)", upload_to=bird_photo_path, blank=True,
                             help_text="Privada: solo sale en el PDF que descargue esa cuenta.")
    created_at = models.DateTimeField("añadida", auto_now_add=True)

    class Meta:
        verbose_name = "paloma del palomar"
        verbose_name_plural = "palomas de los palomares"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "pigeon"], name="unique_loft_bird")]
        indexes = [models.Index(fields=["user", "status"], name="loftbird_user_status")]

    def __str__(self):
        return f"{self.pigeon_id} · {self.user_id}"


class Pair(models.Model):
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="pairs", verbose_name="año")
    number = models.PositiveSmallIntegerField("número")
    sire = models.ForeignKey("pigeons.Pigeon", on_delete=models.PROTECT, related_name="loft_pairs_as_sire",
                             verbose_name="macho")
    dam = models.ForeignKey("pigeons.Pigeon", on_delete=models.PROTECT, related_name="loft_pairs_as_dam",
                            verbose_name="hembra")
    region = models.ForeignKey(
        "pigeons.Region", on_delete=models.PROTECT, null=True, blank=True, related_name="loft_pairs",
        verbose_name="región donde vuelan sus pichones",
        help_text="La pareja compite en el ranking de esta región. Sin región no entra en ningún ranking.")
    declaration = models.OneToOneField(
        "pigeons.BreedingDeclaration", on_delete=models.SET_NULL, null=True, blank=True, related_name="loft_pair",
        verbose_name="declaración de pichones",
        help_text="Solo existe si la cuenta es dueña del macho y de la hembra: entonces cuenta como prueba.",
    )
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "pareja"
        verbose_name_plural = "parejas"
        ordering = ["season", "number"]
        constraints = [
            models.UniqueConstraint(fields=["season", "number"], name="unique_pair_number"),
            models.UniqueConstraint(fields=["season", "sire", "dam"], name="unique_pair_birds"),
            models.CheckConstraint(condition=models.Q(number__gte=1), name="pair_number_positive"),
        ]

    def __str__(self):
        return f"{self.season.year} · {_('Pareja')} {self.number}"


class SeasonBird(models.Model):
    class Category(models.TextChoices):
        LOFT = "loft", _("Del palomar")
        YOUNG = "young", _("Pichón")
        OTHER = "other", _("Otra")

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="birds", verbose_name="año")
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.CASCADE, related_name="season_entries",
                               verbose_name="paloma")
    category = models.CharField("apartado", max_length=5, choices=Category.choices, default=Category.LOFT)
    pair = models.ForeignKey(Pair, on_delete=models.SET_NULL, null=True, blank=True, related_name="youngsters",
                             verbose_name="hijo de la pareja")
    declared_at = models.DateTimeField(
        "declarado como pichón de la pareja", null=True, blank=True, db_index=True,
        help_text="Cuándo se puso en esta pareja. Para el ranking tiene que ser antes de la temporada de pichones.")
    created_at = models.DateTimeField("añadida", auto_now_add=True)

    class Meta:
        verbose_name = "paloma del año"
        verbose_name_plural = "palomas del año"
        ordering = ["season", "category", "pigeon__ring"]
        constraints = [models.UniqueConstraint(fields=["season", "pigeon"], name="unique_bird_per_season")]
        indexes = [models.Index(fields=["season", "category"], name="seasonbird_category")]

    def __str__(self):
        return f"{self.season.year} · {self.pigeon_id} · {self.category}"


class RingSeries(models.Model):
    """Serie de anillas compradas para un año, por ejemplo «AU 2027 ARPU» de la 1001 a la 1100."""

    MAX_SIZE = 2000

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="ring_series", verbose_name="año")
    prefix = models.CharField("principio de la anilla", max_length=30,
                              help_text="Todo menos el número final, como en la anilla: «AU 2027 ARPU».")
    first = models.PositiveIntegerField("desde el número")
    last = models.PositiveIntegerField("hasta el número")
    created_at = models.DateTimeField("añadida", auto_now_add=True)

    class Meta:
        verbose_name = "serie de anillas"
        verbose_name_plural = "series de anillas"
        ordering = ["season", "prefix", "first"]

    def __str__(self):
        return f"{self.prefix} {self.first}–{self.last}"

    @property
    def size(self):
        return self.last - self.first + 1


class CoherenceReview(Pair):
    """Solo para el panel: la página «Revisión de coherencia» (loft/coherence.py)."""

    class Meta:
        proxy = True
        verbose_name = "revisión de coherencia"
        verbose_name_plural = "revisión de coherencia"


class PigeonNote(models.Model):
    """Nota privada: solo la ve la cuenta que la escribió."""

    class Category(models.TextChoices):
        SOLD = "sold", _("La vendí")
        GIFTED = "gifted", _("La regalé")
        LOST = "lost", _("Se perdió")
        DEAD = "dead", _("Se murió")
        OTHER = "other", _("Otro")

    # Categorías que cambian la situación de la paloma en el palomar.
    STATUS_FOR = {"sold": "sold", "gifted": "gifted", "lost": "lost", "dead": "dead"}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pigeon_notes",
                             verbose_name="cuenta")
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.CASCADE, related_name="private_notes",
                               verbose_name="paloma")
    category = models.CharField("categoría", max_length=6, choices=Category.choices)
    body = models.TextField("nota", max_length=1000, blank=True)
    happened_on = models.DateField("fecha", null=True, blank=True)
    created_at = models.DateTimeField("escrita", auto_now_add=True)

    class Meta:
        verbose_name = "nota privada"
        verbose_name_plural = "notas privadas"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "pigeon"], name="note_user_pigeon")]

    def __str__(self):
        return f"{self.pigeon_id} · {self.category}"


def record_photo_path(instance, filename):
    return f"loft/{timezone.now():%Y/%m}/{instance.public_id}.jpg"


class RecordUpload(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "En cola para leer con IA"
        READ = "read", "Leída, falta revisar"
        SAVED = "saved", "Guardada"
        DISCARDED = "discarded", "Descartada"
        REJECTED = "rejected", "Foto no válida"

    class Problem(models.TextChoices):
        SMALL = "small", _("La foto es muy pequeña")
        DARK = "dark", _("La foto está oscura")
        BLURRY = "blurry", _("La foto está borrosa o movida")
        CUT = "cut", _("Falta parte de la hoja")
        GLARE = "glare", _("Hay reflejos que tapan las anillas")
        NOT_RECORDS = "not_records", _("No parecen registros de palomas")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="record_uploads",
                             verbose_name="cuenta")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="uploads", verbose_name="año")
    photo = models.FileField("foto (reducida y sin metadatos)", upload_to=record_photo_path, blank=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.READ, db_index=True)
    problem = models.CharField("problema de la foto", max_length=12, choices=Problem.choices, blank=True)
    checked_by = models.CharField("detectado por", max_length=6, blank=True, help_text="«local» (sin gastar IA) o «ia».")
    ai_used = models.BooleanField("leída con IA", default=False)
    ai_model = models.CharField("modelo", max_length=60, blank=True)
    ai_input_tokens = models.PositiveIntegerField("tokens de entrada", default=0)
    ai_output_tokens = models.PositiveIntegerField("tokens de salida", default=0)
    ai_error = models.CharField("error de la IA", max_length=300, blank=True)
    data = models.JSONField("lo que se leyó", default=dict, blank=True)
    attested_at = models.DateTimeField("confirmación del criador", null=True, blank=True)
    created_at = models.DateTimeField("subida", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "foto de registros"
        verbose_name_plural = "fotos de registros del palomar"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.season.year} · {self.user.display_name}"


class OwnershipClaim(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Pendiente"
        APPROVED = "approved", "Aprobado"
        REJECTED = "rejected", "Rechazado"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ownership_claims",
                             verbose_name="cuenta")
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.CASCADE, related_name="ownership_claims",
                               verbose_name="paloma")
    results_label = models.CharField("palomar en los resultados", max_length=120, blank=True)
    status = models.CharField("estado", max_length=8, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField("pedido", auto_now_add=True)
    resolved_at = models.DateTimeField("decidido", null=True, blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+", verbose_name="decidió")

    class Meta:
        verbose_name = "pedido de dueño"
        verbose_name_plural = "pedidos de dueño (palomas importadas)"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "pigeon"], condition=models.Q(status="open"),
                                    name="unique_open_claim"),
        ]

    def __str__(self):
        return f"{self.pigeon_id} · {self.user_id} · {self.status}"
