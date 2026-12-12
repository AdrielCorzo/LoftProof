import calendar
from datetime import date

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex, OpClass
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Upper
from django.utils.translation import gettext_lazy as _

from .rings import MAX_RING_LENGTH, ring_country_year, ring_key, tidy_ring

# Orden de los rankings de palomas: puntuación (4 decimales) y confianza. Los empates los ordena después
# pigeons/tiebreak.py, solo con resultados de carreras (nunca la anilla); «id» solo deja la consulta fija.
# Primero las que tienen puntuación (scored): las demás salen «sin puntuación» y siempre detrás.
RANKING_ORDER = ("-scored", "-score", "-score_confidence", "id")
RANKING_FIELDS = ("scored", "score", "score_confidence")  # los que ordenan, de mayor a menor


def ranking_order(prefix: str = "") -> list:
    """RANKING_ORDER para consultas que llegan a la paloma por una relación (p. ej. prefix="pigeon__")."""
    from django.db.models import F

    order = []
    for key in RANKING_ORDER:
        name = prefix + key.lstrip("-")
        if key.startswith("-"):
            order.append(F(name).desc())
        else:
            order.append(F(name).asc(nulls_last=True))
    return order


class Pigeon(models.Model):
    class Sex(models.TextChoices):
        MALE = "M", _("Macho")
        FEMALE = "H", _("Hembra")

    class LinkStatus(models.TextChoices):
        VERIFIED = "verified", _("Verificada")
        PENDING = "pending", _("Sin prueba todavía")
        DISPUTED = "disputed", _("En disputa")
        REJECTED = "rejected", _("Vínculo rechazado")

    ring = models.CharField(
        "clave de la anilla", max_length=MAX_RING_LENGTH, unique=True,
        help_text="Clave interna para no duplicar palomas (PAÍS-AA-NÚMERO en las estándar). En la web se enseña "
                  "la anilla tal como apareció.")
    ring_raw = models.CharField("anilla tal como aparece", max_length=MAX_RING_LENGTH, blank=True)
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
    score_updated_at = models.DateTimeField("puntuación calculada", null=True, blank=True, db_index=True)
    score_delta = models.FloatField("variación en el último cálculo", default=0.0)
    score_results = models.PositiveIntegerField("resultados usados en la puntuación", default=0)
    score_relatives = models.PositiveIntegerField("parientes con resultados", default=0)
    # Por distancia (cortes de la AU, en el panel). Vacío = la familia no tiene resultados de esa distancia.
    score_sprint = models.FloatField("puntuación de velocidad", null=True, blank=True)
    score_middle = models.FloatField("puntuación de medio fondo", null=True, blank=True)
    score_long = models.FloatField("puntuación de fondo", null=True, blank=True)
    scored = models.BooleanField(
        "tiene puntuación", default=False, db_index=True,
        help_text="Corrió al menos 2 carreras que cuentan, o tiene al menos 2 hijos que corrieron (panel). Si no, "
                  "se muestra «sin puntuación» y no entra en los rankings.")
    manual_adjust = models.FloatField(
        "ajuste manual (puntos)", default=0.0,
        help_text="Se suma a la puntuación calculada. Solo para corregir errores de datos; se muestra en la ficha.")
    manual_reason = models.CharField("motivo del ajuste manual", max_length=300, blank=True)
    ranking_hidden = models.BooleanField("fuera del ranking", default=False,
                                         help_text="Por ejemplo, mientras se investiga un fraude.")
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
            # Ranking: ordenar millones de palomas por puntuación sin recorrer la tabla.
            models.Index(fields=list(RANKING_ORDER), name="pigeon_ranking"),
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
            return self.owner.public_name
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
        if self.manual_adjust and not (self.manual_reason or "").strip():
            errors["manual_reason"] = "Escribe el motivo del ajuste manual."
        if errors:
            raise ValidationError(errors)

    @property
    def ring_display(self):
        """La anilla tal como apareció la primera vez (resultados, pedigrí o palomar), sin abreviar."""
        return self.ring_raw or self.ring

    @property
    def shown_score(self):
        """La puntuación que se enseña: None si no tiene datos suficientes («sin puntuación»)."""
        return self.score if self.scored else None

    def save(self, *args, **kwargs):
        if self.ring:
            text = tidy_ring(self.ring)
            key = ring_key(text)
            if not self.ring_raw and text != key:
                self.ring_raw = text
            self.ring = key
            parsed = ring_country_year(self.ring)
            if parsed:
                self.country = self.country or parsed[0]
                self.year = self.year or parsed[1]
        if self.owner_id and not self.owner_label:
            self.owner_label = self.owner.loft_name.strip()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "ring" in update_fields:
            kwargs["update_fields"] = list(set(update_fields) | {"ring_raw", "country", "year"})
        super().save(*args, **kwargs)


class RingAlias(models.Model):
    """Otra forma de escribir la anilla de una paloma («AU-2026-CORZ-15», «15-AU26-CORZO»…).

    Cada fuente (derbies, Benzing, libretas) escribe la misma anilla a su manera. Las variantes las añade el
    equipo o el criador al importar su palomar, y sirven para que los resultados y las búsquedas encuentren la
    paloma aunque la anilla venga escrita distinto. Solo se guardan variantes completas (país o federación,
    año y, en EE. UU., el club); las cortas como «015/26» se reconocen solo dentro del palomar de su dueño
    (pigeons/lookup.py)."""

    pigeon = models.ForeignKey(Pigeon, on_delete=models.CASCADE, related_name="ring_aliases", verbose_name="paloma")
    key = models.CharField("clave de la variante", max_length=MAX_RING_LENGTH, unique=True)
    raw = models.CharField("variante tal como aparece", max_length=MAX_RING_LENGTH)
    source = models.CharField("de dónde sale", max_length=120, blank=True)
    created_at = models.DateTimeField("añadida", auto_now_add=True)

    class Meta:
        verbose_name = "variante de anilla"
        verbose_name_plural = "variantes de anilla"
        ordering = ["pigeon", "raw"]

    def __str__(self):
        return self.raw

    def clean(self):
        from .lookup import is_complete

        text = tidy_ring(self.raw)
        key = ring_key(text)
        if not key:
            raise ValidationError({"raw": "Escribe la anilla."})
        if not is_complete(text):
            raise ValidationError({"raw": "Solo variantes completas: país o federación, año y, en EE. UU., el club "
                                          "(por ejemplo «AU-2026-CORZ-15»). Las cortas solo valen dentro del palomar."})
        if self.pigeon_id and key == Pigeon.objects.filter(pk=self.pigeon_id).values_list("ring", flat=True).first():
            raise ValidationError({"raw": "Es la misma anilla de la paloma."})
        if Pigeon.objects.filter(ring=key).exclude(pk=self.pigeon_id).exists():
            raise ValidationError({"raw": "Esa anilla es de otra paloma."})
        if RingAlias.objects.filter(key=key).exclude(pk=self.pk).exists():
            raise ValidationError({"raw": "Esa variante ya está guardada en otra paloma."})

    def save(self, *args, **kwargs):
        self.raw = tidy_ring(self.raw)
        self.key = ring_key(self.raw)
        super().save(*args, **kwargs)


class Region(models.Model):
    """Zona donde vuelan los pichones de una pareja, con sus épocas de cría y de carreras.

    Las fechas se guardan como día y mes porque se repiten cada año. El «año del palomar» es el año de
    las anillas de los pichones; los desfases dicen en qué año cae cada época respecto a ese año
    (−1 = el año anterior, 0 = el mismo, 1 = el siguiente). Si el final cae antes que el principio en
    el calendario, termina al año siguiente.

    Cierre de declaraciones de la cosecha de un año = primer día de la temporada de pichones."""

    class Continent(models.TextChoices):
        NORTH_AMERICA = "na", _("América del Norte y el Caribe")
        SOUTH_AMERICA = "sa", _("América del Sur")
        EUROPE = "eu", _("Europa")
        ASIA = "as", _("Asia y Oriente Medio")
        AFRICA = "af", _("África")
        OCEANIA = "oc", _("Oceanía")

    code = models.SlugField("código", max_length=20, unique=True, help_text="Sale en la dirección: ?region=us.")
    name_es = models.CharField("nombre en español", max_length=80)
    name_en = models.CharField("nombre en inglés", max_length=80)
    continent = models.CharField("continente", max_length=2, choices=Continent.choices, blank=True,
                                 help_text="Agrupa las regiones en los desplegables y en la página de fechas.")
    dates_verified = models.BooleanField(
        "fechas confirmadas", default=False,
        help_text="Márcalo cuando el inicio de la temporada de pichones esté comprobado con el calendario de la "
                  "federación o de los clubes del país. Sin marcar, la web avisa de que la fecha es provisional.")
    countries = models.CharField("países (orientativo)", max_length=200, blank=True,
                                 help_text="Códigos de 2 letras separados por comas. Solo informativo.")
    active = models.BooleanField("disponible", default=False,
                                 help_text="Solo las disponibles se pueden elegir al declarar parejas y en el ranking.")
    position = models.PositiveSmallIntegerField(
        "orden", default=0, help_text="La de orden más bajo es la región por defecto. En las listas, las de orden "
                                      "menor que 10 salen primero en su continente; las demás, por nombre.")
    breeding_start_month = models.PositiveSmallIntegerField("cría: mes de inicio", default=12)
    breeding_start_day = models.PositiveSmallIntegerField("cría: día de inicio", default=1)
    breeding_start_offset = models.SmallIntegerField(
        "cría: año de inicio", default=-1, help_text="−1 = empieza el año anterior al de las anillas.")
    breeding_end_month = models.PositiveSmallIntegerField("cría: mes final", default=5)
    breeding_end_day = models.PositiveSmallIntegerField("cría: día final", default=31)
    young_start_month = models.PositiveSmallIntegerField("pichones: mes de inicio", default=8)
    young_start_day = models.PositiveSmallIntegerField("pichones: día de inicio", default=1)
    young_start_offset = models.SmallIntegerField(
        "pichones: año de inicio", default=0,
        help_text="0 = vuelan el mismo año de sus anillas; 1 = el año siguiente (hemisferio sur, por ejemplo).")
    young_end_month = models.PositiveSmallIntegerField("pichones: mes final", default=12)
    young_end_day = models.PositiveSmallIntegerField("pichones: día final", default=31)
    old_start_month = models.PositiveSmallIntegerField("adultas: mes de inicio", default=2)
    old_start_day = models.PositiveSmallIntegerField("adultas: día de inicio", default=1)
    old_end_month = models.PositiveSmallIntegerField("adultas: mes final", default=7)
    old_end_day = models.PositiveSmallIntegerField("adultas: día final", default=31)
    notes = models.TextField("notas internas", blank=True)
    updated_at = models.DateTimeField("modificada", auto_now=True)

    class Meta:
        verbose_name = "región"
        verbose_name_plural = "regiones y temporadas"
        ordering = ["position", "code"]

    def __str__(self):
        return self.name_es

    @property
    def name(self):
        from django.utils.translation import get_language

        return self.name_en if (get_language() or "").startswith("en") else self.name_es

    def clean(self):
        errors = {}
        for prefix in ("breeding_start", "breeding_end", "young_start", "young_end", "old_start", "old_end"):
            month, day = getattr(self, f"{prefix}_month"), getattr(self, f"{prefix}_day")
            if not 1 <= month <= 12:
                errors[f"{prefix}_month"] = "Entre 1 y 12."
            elif not 1 <= day <= calendar.monthrange(2000, month)[1]:
                errors[f"{prefix}_day"] = "Ese mes no tiene ese día."
        if self.breeding_start_offset not in (-1, 0):
            errors["breeding_start_offset"] = "−1 (año anterior) o 0 (mismo año)."
        if self.young_start_offset not in (0, 1):
            errors["young_start_offset"] = "0 (mismo año) o 1 (año siguiente)."
        if errors:
            raise ValidationError(errors)

    # ------------------------------------------------------------ fechas de una cosecha
    @staticmethod
    def _date(year, month, day):
        return date(year, month, min(day, calendar.monthrange(year, month)[1]))

    def _period(self, prefix, start_year):
        start = self._date(start_year, getattr(self, f"{prefix}_start_month"), getattr(self, f"{prefix}_start_day"))
        end_md = (getattr(self, f"{prefix}_end_month"), getattr(self, f"{prefix}_end_day"))
        end_year = start_year + (1 if end_md < (start.month, start.day) else 0)
        return start, self._date(end_year, *end_md)

    def breeding(self, season_year):
        """(inicio, final) de la cría de los pichones con anilla de ese año."""
        return self._period("breeding", season_year + self.breeding_start_offset)

    def young_season(self, season_year):
        """(inicio, final) de la temporada en que vuelan como pichones las palomas con anilla de ese año."""
        return self._period("young", season_year + self.young_start_offset)

    def old_season(self, race_year):
        """(inicio, final) de la temporada de adultas que empieza ese año."""
        return self._period("old", race_year)

    def deadline(self, season_year):
        """Primer día de la temporada de pichones: la pareja y sus pichones tienen que estar declarados antes."""
        return self.young_season(season_year)[0]

    def open_season(self, today):
        """El año de anillas cuyo plazo de declaración sigue abierto (el más próximo)."""
        year = today.year - self.young_start_offset
        while self.deadline(year) <= today:
            year += 1
        return year

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from django.core.cache import cache

        cache.delete("loftproof:ranking-regions")

    @classmethod
    def available(cls):
        return cls.objects.filter(active=True).order_by("position", "code")

    @classmethod
    def grouped(cls, regions):
        """[(nombre del continente, [regiones])] en el orden de Continent; las que no tienen, al final.

        Dentro de cada continente van primero las de orden menor que 10 (para fijar alguna arriba desde el
        panel) y el resto por nombre en el idioma de la página."""
        labels = dict(cls.Continent.choices)
        groups = {code: [] for code in labels}
        for region in regions:
            groups.setdefault(region.continent if region.continent in labels else "", []).append(region)
        return [(labels.get(code, _("Otras regiones")),
                 sorted(rows, key=lambda r: (min(r.position, 10), r.name.casefold(), r.code)))
                for code, rows in groups.items() if rows]

    @classmethod
    def default(cls):
        return cls.available().first()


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
    ring = models.CharField("anilla del pichón", max_length=MAX_RING_LENGTH, db_index=True)

    class Meta:
        verbose_name = "pichón declarado"
        verbose_name_plural = "pichones declarados"
        constraints = [
            models.UniqueConstraint(fields=["declaration", "ring"], name="unique_declared_youngster"),
        ]

    def __str__(self):
        return self.ring

    def save(self, *args, **kwargs):
        self.ring = ring_key(self.ring)
        super().save(*args, **kwargs)


class ScoringConfig(models.Model):
    """Parámetros de la puntuación familiar. Hay una sola fila; se edita en el panel.

    Al guardar, todas las palomas con datos se recalculan poco a poco (temporizador cada hora)."""

    # Parentesco: cuánto pesa un resultado según quién lo logró.
    w_self = models.FloatField("la propia paloma", default=1.0)
    w_parent = models.FloatField("padre o madre", default=0.5)
    w_child = models.FloatField("hijos", default=0.5)
    w_sibling = models.FloatField("hermanos", default=0.5)
    w_half_sibling = models.FloatField("medios hermanos", default=0.25)
    w_grandparent = models.FloatField("abuelos", default=0.25)
    w_grandchild = models.FloatField("nietos", default=0.25)
    w_uncle = models.FloatField("tíos", default=0.25)
    w_nephew = models.FloatField("sobrinos", default=0.25)
    w_cousin = models.FloatField("primos", default=0.125)
    # Tipo de carrera.
    tier_final = models.FloatField("final de derby", default=1.5)
    tier_national = models.FloatField("nacional", default=1.3)
    tier_hotspot = models.FloatField("hot spot", default=1.0)
    tier_club = models.FloatField("club", default=0.7)
    # Otros factores.
    yearly_decay = models.FloatField("lo que conserva un resultado cada año", default=0.85,
                                     help_text="0,85 = cada año un resultado pesa un 15 % menos.")
    field_size_adjust = models.BooleanField("tener en cuenta el tamaño del lote", default=True)
    field_size_full = models.PositiveIntegerField(
        "lote de referencia (vale 1)", default=1000,
        help_text="El lote vale log10(palomas) ÷ log10(este número): con 1.000, 100 palomas = 0,67 y 10.000 = 1,33.")
    min_field_size = models.PositiveIntegerField(
        "palomas mínimas para que una carrera cuente", default=100,
        help_text="Las carreras con menos palomas no cuentan para ninguna puntuación.")
    field_size_cap = models.FloatField(
        "tope del factor de lote", default=0.0,
        help_text="0 = sin tope: un derby de 10.000 o más palomas cuenta más que uno de 1.000.")
    min_own_races = models.PositiveSmallIntegerField(
        "carreras propias para tener puntuación", default=2,
        help_text="Con menos, la paloma sale «sin puntuación» (salvo por sus hijos, abajo). Perderse cuenta como carrera.")
    min_children_raced = models.PositiveSmallIntegerField(
        "o hijos que corrieron", default=2,
        help_text="Reproductoras que nunca corrieron: tienen puntuación si al menos tantos hijos corrieron carreras.")
    lost_performance = models.FloatField("rendimiento de una paloma perdida", default=15.0,
                                         help_text="De 0 a 100. Ganar = 100; mitad de tabla ≈ 51.")
    verify_pending = models.FloatField("peso de un vínculo sin prueba", default=0.5,
                                       help_text="Verificado = 1; en disputa o rechazado = 0.")
    smoothing_k = models.FloatField("prudencia con pocos datos (K)", default=3.0,
                                    help_text="Más alto = hacen falta más resultados para alejarse de 50.")
    # Distancias (millas), con los cortes de la AU.
    middle_from_miles = models.FloatField(
        "medio fondo desde (millas)", default=250.0,
        help_text="Por debajo es velocidad. La AU usa 250 millas como carrera corta en el All Distance Ace.")
    long_from_miles = models.FloatField(
        "fondo desde (millas)", default=350.0,
        help_text="La AU: medio fondo hasta 349 millas, fondo desde 350.")
    manual_adjust_limit = models.FloatField("ajuste manual máximo (± puntos)", default=10.0)
    # Ranking de parejas reproductoras: cuánto cuenta el resultado de cada pariente de la pareja.
    pair_w_child = models.FloatField("hijos de la pareja (de los dos)", default=1.0)
    pair_w_half_child = models.FloatField("hijos de uno solo, con otra pareja", default=0.5)
    pair_w_sibling = models.FloatField("hermanos del macho o de la hembra", default=0.5)
    pair_w_parent = models.FloatField("padres del macho o de la hembra", default=0.5)
    pair_w_self = models.FloatField("el macho y la hembra (sus propios resultados)", default=0.5)
    pair_w_grandchild = models.FloatField("nietos", default=0.25)
    pair_w_nephew = models.FloatField("sobrinos", default=0.25)
    pair_w_half_sibling = models.FloatField("medios hermanos", default=0.25)
    pair_w_grandparent = models.FloatField("abuelos", default=0.25)
    pair_w_uncle = models.FloatField("tíos", default=0.25)
    pair_w_cousin = models.FloatField("primos", default=0.125)
    pair_result_k = models.FloatField(
        "fiabilidad de cada pariente (K)", default=1.0,
        help_text="Un pariente con muchos resultados pesa más que uno con un solo resultado. 0 = todos pesan igual.")
    pair_min_children = models.PositiveSmallIntegerField(
        "pichones de la pareja con resultados, como mínimo", default=2,
        help_text="Evita que una pareja con un solo pichón afortunado encabece el ranking.")
    pair_smoothing_k = models.FloatField("prudencia con pocos datos en parejas (K)", default=2.0)
    pair_yearly_decay = models.FloatField(
        "lo que conserva un resultado cada temporada (ranking actual de parejas)", default=0.90,
        help_text="0,90 = cada temporada pesa un 10 % menos. El ranking de un año no usa antigüedad.")
    pair_max_years = models.PositiveSmallIntegerField(
        "temporadas atrás que cuentan (ranking actual de parejas)", default=2,
        help_text="2 = cuentan esta temporada y las 2 anteriores; los pichones de hace 3 o más ya no aportan.")
    ranking_home_size = models.PositiveSmallIntegerField("parejas del ranking en la portada", default=10)
    # Palomar completo y revisión de coherencia.
    complete_coverage = models.FloatField(
        "palomar completo desde (fracción de anillas declaradas)", default=0.90,
        help_text="0,90 = el criador declaró al menos el 90 % de las anillas que compró ese año. "
                  "Sus parejas salen en el ranking principal.")
    max_young_per_pair = models.PositiveSmallIntegerField(
        "pichones por pareja y año: avisar desde", default=14,
        help_text="Más que esto sale en «Revisión de coherencia».")
    change_note = models.CharField("motivo del último cambio", max_length=300, blank=True)
    updated_at = models.DateTimeField("modificado", auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", verbose_name="modificado por")

    class Meta:
        verbose_name = "parámetros de la puntuación"
        verbose_name_plural = "parámetros de la puntuación"

    def __str__(self):
        return "Parámetros de la puntuación"

    def clean(self):
        errors = {}
        for name in ("w_self", "w_parent", "w_child", "w_sibling", "w_half_sibling", "w_grandparent", "w_grandchild",
                     "w_uncle", "w_cousin", "tier_final", "tier_national", "tier_hotspot", "tier_club"):
            if not 0 <= getattr(self, name) <= 5:
                errors[name] = "Entre 0 y 5."
        for name in ("yearly_decay", "pair_yearly_decay"):
            if not 0 < getattr(self, name) <= 1:
                errors[name] = "Entre 0 (sin incluir) y 1."
        if not 2 <= self.min_field_size <= 100000:
            errors["min_field_size"] = "Entre 2 y 100.000."
        if self.pair_max_years > 50:
            errors["pair_max_years"] = "Como máximo 50."
        if self.field_size_cap < 0:
            errors["field_size_cap"] = "0 (sin tope) o más."
        if not 0 < self.middle_from_miles < self.long_from_miles <= 2000:
            errors["long_from_miles"] = "El fondo tiene que empezar después del medio fondo (y hasta 2.000 millas)."
        if not 0 <= self.lost_performance <= 100:
            errors["lost_performance"] = "Entre 0 y 100."
        if not 0 <= self.verify_pending <= 1:
            errors["verify_pending"] = "Entre 0 y 1."
        if not 0 < self.smoothing_k <= 50:
            errors["smoothing_k"] = "Entre 0 (sin incluir) y 50."
        if not 0 <= self.manual_adjust_limit <= 50:
            errors["manual_adjust_limit"] = "Entre 0 y 50."
        for name in ("w_nephew", "pair_w_child", "pair_w_half_child", "pair_w_sibling", "pair_w_parent", "pair_w_self",
                     "pair_w_grandchild", "pair_w_nephew", "pair_w_half_sibling", "pair_w_grandparent",
                     "pair_w_uncle", "pair_w_cousin"):
            if not 0 <= getattr(self, name) <= 5:
                errors[name] = "Entre 0 y 5."
        if not 0 <= self.pair_result_k <= 50:
            errors["pair_result_k"] = "Entre 0 y 50."
        if not 0 < self.pair_smoothing_k <= 50:
            errors["pair_smoothing_k"] = "Entre 0 (sin incluir) y 50."
        if not 1 <= self.min_own_races <= 50:
            errors["min_own_races"] = "Entre 1 y 50."
        if not 1 <= self.min_children_raced <= 50:
            errors["min_children_raced"] = "Entre 1 y 50."
        if not 1 <= self.pair_min_children <= 100:
            errors["pair_min_children"] = "Entre 1 y 100."
        if self.field_size_full < 10:
            errors["field_size_full"] = "Al menos 10."
        if not 1 <= self.ranking_home_size <= 100:
            errors["ranking_home_size"] = "Entre 1 y 100."
        if not 0 < self.complete_coverage <= 1:
            errors["complete_coverage"] = "Entre 0 (sin incluir) y 1."
        if not 2 <= self.max_young_per_pair <= 200:
            errors["max_young_per_pair"] = "Entre 2 y 200."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.pk = 1  # siempre la misma fila
        super().save(*args, **kwargs)
        from django.core.cache import cache

        cache.delete(SCORING_CACHE_KEY)


SCORING_CACHE_KEY = "loftproof:scoring-config"


class PairScore(models.Model):
    """Puntuación de una pareja reproductora (macho × hembra) en una región.

    Solo cuentan las palomas declaradas a tiempo en esa región (pigeons/pairs.py). year = 0 es el ranking actual
    (últimas temporadas); si no, el año de las carreras. age: todas las carreras, solo como pichones o solo como
    adultas.
    El ajuste manual y «fuera del ranking» los pone el equipo y no se pierden al recalcular."""

    class Age(models.TextChoices):
        ALL = "all", _("Pichones y adultas")
        YOUNG = "young", _("Pichones")
        OLD = "old", _("Adultas")

    sire = models.ForeignKey(Pigeon, on_delete=models.CASCADE, related_name="pair_scores_as_sire", verbose_name="macho")
    dam = models.ForeignKey(Pigeon, on_delete=models.CASCADE, related_name="pair_scores_as_dam", verbose_name="hembra")
    region = models.ForeignKey(Region, on_delete=models.CASCADE, related_name="pair_scores", verbose_name="región")
    year = models.PositiveSmallIntegerField("año de las carreras", default=0, help_text="0 = ranking actual (últimas temporadas).")
    age = models.CharField("carreras", max_length=5, choices=Age.choices, default=Age.ALL)
    score = models.FloatField("puntuación (todos los hijos)", default=50.0,
                              help_text="Cuenta todos los resultados, también las palomas perdidas.")
    score_delta = models.FloatField("variación en el último cálculo", default=0.0)
    confidence = models.FloatField("confianza", default=0.0)
    score_returned = models.FloatField(
        "puntuación sin perdidas", null=True, blank=True,
        help_text="Sin las carreras en que se perdió cada pariente; sus demás carreras sí cuentan.")
    confidence_returned = models.FloatField("confianza sin perdidas", default=0.0)
    competitors = models.PositiveIntegerField("parientes que compitieron", default=0)
    children = models.PositiveIntegerField("hijos registrados", default=0)
    children_competed = models.PositiveIntegerField("pichones de la pareja con resultados", default=0)
    children_returned = models.PositiveIntegerField(
        "pichones de la pareja con resultados sin perderse", default=0,
        help_text="Pichones con al menos una carrera en la que no se perdieron.")
    children_declared = models.PositiveIntegerField(
        "pichones declarados a tiempo", default=0, help_text="En esta región, antes de su temporada de pichones.")
    seasons = models.PositiveSmallIntegerField("temporadas con pichones que cuentan", default=0)
    complete = models.BooleanField(
        "palomar completo", default=False, db_index=True,
        help_text="Los años de sus pichones tienen declaradas casi todas las anillas compradas: ranking principal.")
    results = models.PositiveIntegerField("resultados", default=0)
    breakdown = models.JSONField("de dónde sale", default=dict, blank=True,
                                 help_text="Por parentesco: cuántos compitieron y su rendimiento medio.")
    manual_adjust = models.FloatField("ajuste manual (puntos)", default=0.0)
    manual_reason = models.CharField("motivo del ajuste manual", max_length=300, blank=True)
    ranking_hidden = models.BooleanField("fuera del ranking", default=False)
    stale = models.BooleanField("pendiente de recalcular", default=True, db_index=True)
    updated_at = models.DateTimeField("calculada", null=True, blank=True, db_index=True)

    class Meta:
        verbose_name = "pareja reproductora (ranking)"
        verbose_name_plural = "parejas reproductoras (ranking)"
        ordering = ["region", "year", "age", "-score"]
        constraints = [models.UniqueConstraint(fields=["sire", "dam", "region", "year", "age"],
                                               name="unique_pair_score_region")]
        indexes = [
            models.Index(fields=["region", "age", "year", "-score", "-confidence", "id"],
                         name="pairscore_region_ranking"),
            models.Index(fields=["region", "age", "year", "-score_returned", "-confidence_returned", "id"],
                         name="pairscore_region_returned"),
            models.Index(fields=["year", "age", "stale"], name="pairscore_head_stale"),
        ]

    def __str__(self):
        label = f" {self.year}" if self.year else ""
        age = "" if self.age == self.Age.ALL else f" · {self.get_age_display()}"
        return f"{self.sire.ring} × {self.dam.ring} ({self.region.code}{label}{age})"

    def clean(self):
        if self.manual_adjust and not (self.manual_reason or "").strip():
            raise ValidationError({"manual_reason": "Escribe el motivo del ajuste manual."})
