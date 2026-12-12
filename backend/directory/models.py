"""Directorio de one loft y clubes.

Cada ficha la revisa LoftProof con la información pública del organizador (una auditoría con fecha y fuentes) antes
de publicarla. «Partner» es el organizador que además comparte sus resultados con LoftProof.
"""
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import get_language, gettext_lazy as _

from . import countries

REVIEW_VALID_DAYS = 425  # pasada una temporada y dos meses, la ficha avisa de que el dato puede estar viejo


class Listing(models.Model):
    class Kind(models.TextChoices):
        ONE_LOFT = "one_loft", "One loft"
        CLUB = "club", "Club"

    class Status(models.TextChoices):
        DRAFT = "draft", "En auditoría (no se ve)"
        PUBLISHED = "published", "Publicada"
        REMOVED = "removed", "Eliminada a petición del organizador"

    class PrizeBasis(models.TextChoices):
        UNKNOWN = "", "Sin dato"
        GUARANTEED = "guaranteed", "Garantizados"
        BY_ENTRIES = "entries", "Según las palomas inscritas"

    kind = models.CharField("tipo", max_length=8, choices=Kind.choices, db_index=True)
    name = models.CharField("nombre", max_length=160)
    slug = models.SlugField("dirección", max_length=90, unique=True,
                            help_text="Parte final de la dirección de la ficha. Tres letras o más, sin cambiarla después.")
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)

    # Dónde está
    country = models.CharField("país", max_length=2, db_index=True, help_text="Código de 2 letras: US, CA, ZW…")
    region = models.CharField("estado o provincia", max_length=80, blank=True,
                              help_text="En Estados Unidos, Canadá y México, el código (FL, ON, JAL). En otros países, el nombre.")
    region_slug = models.SlugField(max_length=80, blank=True, editable=False, db_index=True)
    city = models.CharField("ciudad", max_length=80, blank=True)
    city_slug = models.SlugField(max_length=80, blank=True, editable=False, db_index=True)
    address = models.CharField("dirección postal", max_length=200, blank=True,
                               help_text="Solo la que el organizador publica. Nunca el domicilio de una persona.")
    postal_code = models.CharField("código postal", max_length=12, blank=True)

    # Lo que se ve
    website = models.URLField("web", blank=True)
    results_url = models.URLField("página de resultados", blank=True)
    rules_url = models.URLField("reglamento", blank=True)
    public_email = models.EmailField("email público", blank=True, help_text="El que el organizador publica en su web.")
    public_phone = models.CharField("teléfono público", max_length=30, blank=True)
    manager = models.CharField("responsable", max_length=120, blank=True,
                               help_text="Loft manager o directiva, si el organizador lo publica.")
    affiliation = models.CharField("federación", max_length=120, blank=True, help_text="AU, IF, CU, RPRA…")
    season = models.PositiveSmallIntegerField("temporada", help_text="Año al que corresponden los datos.")
    summary_es = models.TextField("resumen (ES)", blank=True)
    summary_en = models.TextField("resumen (EN)", blank=True)
    rules_es = models.TextField("reglas propias (ES)", blank=True,
                                help_text="Lo que cambia en este país, estado o carrera: vacunas, reemplazos, reparto…")
    rules_en = models.TextField("reglas propias (EN)", blank=True)

    # One loft
    capacity = models.PositiveIntegerField("palomas que acepta", null=True, blank=True)
    currency = models.CharField("moneda", max_length=3, choices=countries.CURRENCIES, default="USD")
    perch_fee = models.DecimalField("percha por paloma", max_digits=10, decimal_places=2, null=True, blank=True)
    activation_fee = models.DecimalField("activación o inscripción por paloma", max_digits=10, decimal_places=2,
                                         null=True, blank=True,
                                         help_text="Lo que se paga después de la carrera de activación. Si no hay "
                                                   "percha, la inscripción.")
    fees_note_es = models.TextField("nota de costos (ES)", blank=True,
                                    help_text="Ofertas (paga 5 y envía 6), reservas, cuándo se paga, reembolsos…")
    fees_note_en = models.TextField("nota de costos (EN)", blank=True)
    prize_total = models.DecimalField("premios en total", max_digits=12, decimal_places=2, null=True, blank=True)
    prize_basis = models.CharField("los premios son", max_length=10, choices=PrizeBasis.choices, blank=True)
    prize_note_es = models.TextField("nota de premios (ES)", blank=True)
    prize_note_en = models.TextField("nota de premios (EN)", blank=True)
    intake_from = models.DateField("recibe palomas desde", null=True, blank=True)
    intake_to = models.DateField("recibe palomas hasta", null=True, blank=True)
    replacements_until = models.DateField("reemplazos hasta", null=True, blank=True)
    clocking = models.CharField("sistema de marcaje", max_length=80, blank=True)

    # Club
    members = models.PositiveIntegerField("socios", null=True, blank=True)
    dues = models.DecimalField("cuota anual", max_digits=10, decimal_places=2, null=True, blank=True)
    combine = models.CharField("combine o agrupación con la que vuela", max_length=120, blank=True)

    # Revisión de LoftProof y relación con el organizador
    partner = models.BooleanField("partner: comparte resultados", default=False)
    partner_since = models.DateField("partner desde", null=True, blank=True)
    reviewed_at = models.DateField("revisada el", null=True, blank=True, editable=False)
    needs_review = models.BooleanField("pendiente de auditoría", default=False,
                                       help_text="Se marca sola cuando el organizador cambia su ficha.")
    confirmed_at = models.DateTimeField("confirmada por el organizador", null=True, blank=True)
    contact_email = models.EmailField("email de contacto (privado)", blank=True,
                                      help_text="A quién escribimos. No se muestra en la ficha.")
    language = models.CharField("idioma del organizador", max_length=2, choices=[("es", "Español"), ("en", "English")],
                                default="en")
    account = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="listings", verbose_name="cuenta del organizador")
    account_created = models.BooleanField("la cuenta la creó el directorio", default=False, editable=False)
    email_opt_out = models.BooleanField("no quiere correos", default=False)
    notified_at = models.DateTimeField("aviso de ficha publicada", null=True, blank=True)
    reminded_at = models.DateTimeField("último recordatorio anual", null=True, blank=True)
    results_invited_at = models.DateTimeField("invitación a subir resultados", null=True, blank=True)
    pedigree_invited_at = models.DateTimeField("invitación a pedir los pedigríes", null=True, blank=True)
    removed_at = models.DateTimeField("eliminada el", null=True, blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)
    updated_at = models.DateTimeField("modificada", auto_now=True)

    class Meta:
        verbose_name = "ficha del directorio"
        verbose_name_plural = "fichas del directorio"
        ordering = ["country", "region", "city", "name"]
        indexes = [models.Index(fields=["kind", "status", "country", "region_slug", "city_slug"],
                                name="listing_place_idx")]

    def __str__(self):
        return self.name

    # ------------------------------------------------------------ guardar
    def clean(self):
        if self.slug and len(self.slug) < 3:
            raise ValidationError({"slug": "Tres letras o más: las de dos se confunden con el código de un país."})

    def save(self, *args, **kwargs):
        self.country = (self.country or "").strip().upper()
        self.region = (self.region or "").strip()
        if self.region.upper() in self.profile.regions:
            self.region = self.region.upper()
        self.region_slug = countries.region_slug(self.country, self.region)
        self.city = (self.city or "").strip()
        self.city_slug = slugify(self.city)
        self.contact_email = (self.contact_email or "").strip().lower()
        if self.partner and not self.partner_since:
            self.partner_since = timezone.localdate()
        super().save(*args, **kwargs)

    # ------------------------------------------------------------ lo que muestra la ficha
    @property
    def profile(self):
        return countries.profile(self.country)

    @property
    def is_one_loft(self):
        return self.kind == self.Kind.ONE_LOFT

    @property
    def is_public(self):
        return self.status == self.Status.PUBLISHED

    @property
    def country_name(self):
        return countries.country_name(self.country)

    @property
    def region_name(self):
        return countries.region_name(self.country, self.region)

    @property
    def place(self):
        """«Rocky Mount, North Carolina, Estados Unidos»."""
        return ", ".join(part for part in (self.city, self.region_name, self.country_name) if part)

    def text(self, name):
        """El texto en el idioma de la página; si falta, el otro."""
        first, second = ("en", "es") if (get_language() or "es").startswith("en") else ("es", "en")
        return getattr(self, f"{name}_{first}") or getattr(self, f"{name}_{second}")

    @property
    def summary(self):
        return self.text("summary")

    @property
    def rules(self):
        return self.text("rules")

    @property
    def fees_note(self):
        return self.text("fees_note")

    @property
    def prize_note(self):
        return self.text("prize_note")

    @property
    def perch_text(self):
        return countries.money(self.perch_fee, self.currency)

    @property
    def activation_text(self):
        return countries.money(self.activation_fee, self.currency)

    @property
    def total_per_bird(self):
        if self.perch_fee is None or self.activation_fee is None:
            return ""
        return countries.money(self.perch_fee + self.activation_fee, self.currency)

    @property
    def prize_text(self):
        return countries.money(self.prize_total, self.currency)

    @property
    def dues_text(self):
        return countries.money(self.dues, self.currency)

    @property
    def review_is_old(self):
        if not self.reviewed_at:
            return True
        return timezone.localdate() - self.reviewed_at > timedelta(days=REVIEW_VALID_DAYS)

    @property
    def latest_audit(self):
        return self.audits.order_by("-date", "-id").first()


class ListingEvent(models.Model):
    """Una fecha del calendario de la ficha: recepción, activación, carreras, final, subasta, reunión."""

    class Kind(models.TextChoices):
        INTAKE = "intake", _("Recepción de palomas")
        ACTIVATION = "activation", _("Carrera de activación")
        HOTSPOT = "hotspot", _("Hot spot")
        RACE = "race", _("Carrera")
        FINAL = "final", _("Final")
        AUCTION = "auction", _("Subasta")
        MEETING = "meeting", _("Reunión")
        OTHER = "other", _("Otra fecha")

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="events", verbose_name="ficha")
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices, default=Kind.RACE)
    name = models.CharField("nombre", max_length=120, blank=True, help_text="Vacío: se muestra el tipo.")
    date = models.DateField("fecha", null=True, blank=True)
    date_to = models.DateField("hasta", null=True, blank=True)
    when = models.CharField("fecha aproximada", max_length=60, blank=True,
                            help_text="Si no hay día exacto: «octubre», «tras la 3.ª carrera»…")
    distance_km = models.DecimalField("distancia (km)", max_digits=7, decimal_places=1, null=True, blank=True)
    note = models.CharField("nota", max_length=200, blank=True)
    position = models.PositiveSmallIntegerField("orden", default=0)

    class Meta:
        verbose_name = "fecha del calendario"
        verbose_name_plural = "calendario"
        ordering = ["position", "date", "id"]

    def __str__(self):
        return self.label

    @property
    def label(self):
        return self.name or str(self.get_kind_display())

    @property
    def distance(self):
        return countries.distance(self.distance_km, self.listing.country)


class Audit(models.Model):
    """Una revisión de la ficha contra lo que publica el organizador. Sin una auditoría completa no se publica."""

    class Result(models.TextChoices):
        COMPLETE = "complete", "Completa: se puede publicar"
        INCOMPLETE = "incomplete", "Falta información"

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="audits", verbose_name="ficha")
    date = models.DateField("fecha", default=timezone.localdate)
    auditor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+", verbose_name="quién la hizo")
    site_ok = models.BooleanField("la web oficial existe y es la de esta ficha", default=False)
    place_ok = models.BooleanField("país, estado y ciudad confirmados", default=False)
    fees_ok = models.BooleanField("costos confirmados en la fuente", default=False)
    calendar_ok = models.BooleanField("fechas y carreras confirmadas", default=False)
    contact_ok = models.BooleanField("hay un contacto público del organizador", default=False)
    sources = models.TextField("fuentes", help_text="Una dirección por línea: de dónde salió cada dato.")
    notes = models.TextField("qué se encontró", blank=True,
                             help_text="Lo que no se pudo confirmar, lo que cambió desde la última revisión…")
    result = models.CharField("resultado", max_length=10, choices=Result.choices, default=Result.INCOMPLETE)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "auditoría de ficha"
        verbose_name_plural = "auditorías de fichas"
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.listing} · {self.date:%Y-%m-%d}"

    @property
    def is_complete(self):
        return self.result == self.Result.COMPLETE

    @property
    def source_list(self):
        return [line.strip() for line in self.sources.splitlines() if line.strip().startswith(("http://", "https://"))]

    def missing(self):
        """Lo que le falta a esta auditoría para darse por completa."""
        needed = [("site_ok", "la web oficial"), ("place_ok", "el lugar"), ("contact_ok", "un contacto público")]
        if self.listing.is_one_loft:
            needed.append(("fees_ok", "los costos"))
        return [label for name, label in needed if not getattr(self, name)]

    def clean(self):
        if self.result == self.Result.COMPLETE and self.listing_id:
            missing = self.missing()
            if missing:
                raise ValidationError(f"No se puede dar por completa sin confirmar: {', '.join(missing)}.")


class OutreachEmail(models.Model):
    """Correo a los organizadores de las fichas. Empieza desactivado: mientras lo esté, no sale ninguno."""

    class Key(models.TextChoices):
        LISTED = "listed", "Ficha publicada (primer aviso)"
        YEARLY = "yearly", "Recordatorio anual para actualizar la ficha"
        RESULTS = "results", "Invitación a subir los resultados"
        PEDIGREES = "pedigrees", "Pedigríes de los participantes antes de la inscripción"

    key = models.CharField("situación", max_length=10, choices=Key.choices, unique=True)
    active = models.BooleanField("activo", default=False,
                                 help_text="Sin marcar, este correo no se envía a nadie (ni a mano ni solo).")
    subject_es = models.CharField("asunto (ES)", max_length=150)
    body_es = models.TextField("texto (ES)", help_text="Una línea en blanco entre párrafos. Se sustituyen {nombre}, "
                                                       "{tipo}, {lugar}, {fecha}, {temporada}, {usuario} y {cierre} "
                                                       "(fecha límite para declarar parejas y pichones).")
    button_es = models.CharField("botón (ES)", max_length=40)
    subject_en = models.CharField("asunto (EN)", max_length=150)
    body_en = models.TextField("texto (EN)")
    button_en = models.CharField("botón (EN)", max_length=40)
    updated_at = models.DateTimeField("modificado", auto_now=True)

    class Meta:
        verbose_name = "correo a organizadores"
        verbose_name_plural = "correos a organizadores"
        ordering = ["key"]

    def __str__(self):
        return self.get_key_display()


def results_path(instance, filename):
    return f"directory/results/{timezone.now():%Y}/{instance.public_id}{instance.extension}"


class ResultsUpload(models.Model):
    """Los resultados de una carrera que sube el organizador (Excel o CSV). No cuentan hasta que el equipo los
    revisa y los importa."""

    class Status(models.TextChoices):
        RECEIVED = "received", "Recibido, falta revisar"
        IMPORTED = "imported", "Importado"
        REJECTED = "rejected", "Rechazado"

    class Tier(models.TextChoices):  # los mismos valores que races.Race.Tier
        FINAL = "final", _("Final")
        HOTSPOT = "hotspot", _("Hot spot")
        CLUB = "club", _("Carrera")
        NATIONAL = "national", _("Nacional")

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="results_uploads",
                                verbose_name="ficha")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+", verbose_name="lo subió")
    race_name = models.CharField("carrera", max_length=120)
    race_date = models.DateField("fecha de la carrera", db_index=True)
    tier = models.CharField("tipo", max_length=10, choices=Tier.choices, default=Tier.CLUB)
    distance_km = models.DecimalField("distancia (km)", max_digits=7, decimal_places=1)
    birds_sent = models.PositiveIntegerField("palomas enviadas")
    release_point = models.CharField("punto de suelta", max_length=120, blank=True)
    temperature_c = models.DecimalField("temperatura (°C)", max_digits=4, decimal_places=1, null=True, blank=True)
    conditions = models.CharField("otras condiciones", max_length=300, blank=True,
                                  help_text="Viento, clima, hora de la suelta… lo que el organizador quiera anotar.")
    file = models.FileField("archivo", upload_to=results_path)
    original_name = models.CharField("nombre del archivo", max_length=200)
    extension = models.CharField(max_length=6, editable=False)
    rows = models.PositiveIntegerField("filas con anilla", default=0)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.RECEIVED, db_index=True)
    note = models.CharField("motivo (lo ve el organizador)", max_length=300, blank=True)
    race = models.ForeignKey("races.Race", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                             verbose_name="carrera creada")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+", verbose_name="lo revisó")
    reviewed_at = models.DateTimeField("revisado", null=True, blank=True)
    created_at = models.DateTimeField("subido", auto_now_add=True)

    class Meta:
        verbose_name = "resultados subidos por un organizador"
        verbose_name_plural = "resultados subidos por organizadores"
        ordering = ["-race_date", "-id"]

    def __str__(self):
        return f"{self.listing} · {self.race_name} ({self.race_date:%Y-%m-%d})"

    @property
    def distance(self):
        return countries.distance(self.distance_km, self.listing.country)

    @property
    def temperature(self):
        """«22 °C», o «72 °F» en los países que usan millas."""
        if self.temperature_c is None:
            return ""
        if self.listing.profile.miles:
            return f"{float(self.temperature_c) * 9 / 5 + 32:.0f} °F"
        return f"{float(self.temperature_c):.0f} °C"


class ListingRace(models.Model):
    """Una carrera que corrió en un one loft o un club del directorio. Une los resultados con la ficha: con ella
    se cuentan las palomas con pedigrí de la ficha y el organizador Partner ve gratis las palomas de sus carreras."""

    class Source(models.TextChoices):
        UPLOAD = "upload", "Resultados que subió el organizador"
        AUTO = "auto", "Mismo organizador o misma página de resultados"
        MANUAL = "manual", "Unida a mano en el panel"

    race = models.OneToOneField("races.Race", on_delete=models.CASCADE, related_name="listing_link",
                                verbose_name="carrera")
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="race_links", verbose_name="ficha")
    source = models.CharField("cómo se unió", max_length=8, choices=Source.choices, default=Source.MANUAL)
    created_at = models.DateTimeField("unida", auto_now_add=True)

    class Meta:
        verbose_name = "carrera de una ficha"
        verbose_name_plural = "carreras de las fichas"
        ordering = ["-race__date"]

    def __str__(self):
        return f"{self.listing} · {self.race}"


class EntryList(models.Model):
    """La lista de inscritos de un one loft para una temporada (Excel o CSV con la anilla y el palomar). Sirve para
    que el organizador vea qué palomas tienen padre y madre en LoftProof y para avisar a sus dueños con cuenta.
    No se publica. Del archivo solo se guardan las anillas y los palomares."""

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="entry_lists", verbose_name="ficha")
    season = models.PositiveSmallIntegerField("temporada")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+", verbose_name="la subió")
    original_name = models.CharField("nombre del archivo", max_length=200)
    rows = models.PositiveIntegerField("palomas", default=0)
    owners_notified = models.PositiveIntegerField("dueños avisados", default=0)
    created_at = models.DateTimeField("subida", auto_now_add=True)

    class Meta:
        verbose_name = "lista de inscritos"
        verbose_name_plural = "listas de inscritos"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.listing} · {self.season} ({self.rows} palomas)"


class Entry(models.Model):
    """Una paloma de una lista de inscritos."""

    entry_list = models.ForeignKey(EntryList, on_delete=models.CASCADE, related_name="entries",
                                   verbose_name="lista")
    ring = models.CharField("anilla tal como aparece", max_length=60)
    ring_key = models.CharField("clave de la anilla", max_length=60, blank=True, db_index=True)
    loft = models.CharField("palomar", max_length=120, blank=True)
    pigeon = models.ForeignKey("pigeons.Pigeon", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                               verbose_name="paloma")
    notified_at = models.DateTimeField("se avisó al dueño", null=True, blank=True)

    class Meta:
        verbose_name = "paloma inscrita"
        verbose_name_plural = "palomas inscritas"
        ordering = ["loft", "ring"]

    def __str__(self):
        return self.ring

