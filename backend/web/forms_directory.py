"""Formulario con el que el organizador corrige y actualiza su ficha del directorio."""
from decimal import Decimal

from django import forms
from django.conf import settings
from django.contrib.auth.forms import SetPasswordForm
from django.forms import inlineformset_factory
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from directory.models import Listing, ListingEvent, ResultsUpload
from directory.results import EXTENSIONS, UnreadableFile, extension_of, read_rows, uploads_today

MILE = Decimal("1.609344")
TEXTS = ("summary", "rules", "fees_note", "prize_note")
SHARED = ["season", "address", "postal_code", "website", "results_url", "rules_url", "public_email", "public_phone",
          "manager", "affiliation"]
ONE_LOFT = ["capacity", "currency", "perch_fee", "activation_fee", "prize_total", "prize_basis", "intake_from",
            "intake_to", "replacements_until", "clocking"]
CLUB = ["members", "dues", "currency", "combine"]
LABELS = {
    "season": _("Temporada"), "address": _("Dirección"), "postal_code": _("Código postal"), "website": _("Web"),
    "results_url": _("Página de resultados"), "rules_url": _("Reglamento"), "public_email": _("Email de contacto"),
    "public_phone": _("Teléfono"), "manager": _("Responsable"), "affiliation": _("Federación"),
    "capacity": _("Palomas que aceptan"), "currency": _("Moneda"), "perch_fee": _("Percha por paloma"),
    "activation_fee": _("Activación por paloma"), "prize_total": _("Premios en total"),
    "prize_basis": _("Los premios son"), "intake_from": _("Reciben palomas desde"),
    "intake_to": _("Reciben palomas hasta"), "replacements_until": _("Reemplazos hasta"),
    "clocking": _("Sistema de marcaje"), "members": _("Socios"), "dues": _("Cuota anual"),
    "combine": _("Combine con el que vuelan"),
}
HELP = {
    "season": _("El año al que corresponden estos datos."),
    "address": _("La dirección donde se reciben las palomas o la del club. No pongas el domicilio de una persona."),
    "public_email": _("Se muestra en la ficha."),
    "activation_fee": _("Lo que se paga después de la carrera de activación. Si no cobran percha, la inscripción."),
}
PRIZE_BASIS = [("", _("Sin indicar")), (Listing.PrizeBasis.GUARANTEED, _("Garantizados")),
               (Listing.PrizeBasis.BY_ENTRIES, _("Según las palomas inscritas"))]


def _language():
    return "en" if (get_language() or "es").startswith("en") else "es"


class ListingForm(forms.ModelForm):
    summary = forms.CharField(label=_("Presentación"), required=False, max_length=1500,
                              widget=forms.Textarea(attrs={"rows": 4}))
    rules = forms.CharField(label=_("Reglas propias"), required=False, max_length=3000,
                            widget=forms.Textarea(attrs={"rows": 5}),
                            help_text=_("Vacunas, reemplazos, reparto de premios, qué pasa con las palomas no activadas…"))
    fees_note = forms.CharField(label=_("Nota sobre los costos"), required=False, max_length=1500,
                                widget=forms.Textarea(attrs={"rows": 3}),
                                help_text=_("Ofertas, reservas, cuándo se paga cada cosa."))
    prize_note = forms.CharField(label=_("Nota sobre los premios"), required=False, max_length=1500,
                                 widget=forms.Textarea(attrs={"rows": 3}))

    class Meta:
        model = Listing
        fields = list(dict.fromkeys(SHARED + ONE_LOFT + CLUB))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        listing = self.instance
        keep = set(SHARED) | set(ONE_LOFT if listing.is_one_loft else CLUB) | {"summary", "rules"}
        if listing.is_one_loft:
            keep |= {"fees_note", "prize_note"}
        for name in list(self.fields):
            if name not in keep:
                del self.fields[name]
        for name, field in self.fields.items():
            if name in LABELS:
                field.label = LABELS[name]
            field.help_text = HELP.get(name, field.help_text if name in TEXTS else "")
            if isinstance(field, forms.DateField):
                field.widget = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
            if isinstance(field, forms.DecimalField):
                field.min_value = 0
                field.widget.attrs.update({"min": "0", "step": "0.01", "inputmode": "decimal"})
        if "prize_basis" in self.fields:
            self.fields["prize_basis"].choices = PRIZE_BASIS
        year = timezone.localdate().year
        self.fields["season"].widget.attrs.update({"min": year - 1, "max": year + 2})
        self.language = _language()
        for name in TEXTS:
            if name in self.fields:
                self.fields[name].initial = getattr(listing, f"{name}_{self.language}")

    def clean_season(self):
        season = self.cleaned_data["season"]
        year = timezone.localdate().year
        if not year - 1 <= season <= year + 2:
            raise forms.ValidationError(_("Escribe el año de la temporada, por ejemplo %(year)s.") % {"year": year})
        return season

    def clean(self):
        data = super().clean()
        start, end = data.get("intake_from"), data.get("intake_to")
        if start and end and end < start:
            self.add_error("intake_to", _("La fecha final no puede ser anterior a la inicial."))
        return data

    def save(self, commit=True):
        listing = super().save(commit=False)
        for name in TEXTS:
            if name in self.cleaned_data:
                setattr(listing, f"{name}_{self.language}", self.cleaned_data[name].strip())
        if commit:
            listing.save()
        return listing


class EventForm(forms.ModelForm):
    """Una fecha del calendario. La distancia se escribe en millas en los países que las usan."""

    distance = forms.DecimalField(label=_("Distancia"), required=False, min_value=0, max_digits=7, decimal_places=1)

    class Meta:
        model = ListingEvent
        fields = ("kind", "name", "date", "when", "note")
        labels = {"kind": _("Tipo"), "name": _("Nombre"), "date": _("Fecha"), "when": _("Fecha aproximada"),
                  "note": _("Nota")}
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, miles=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.miles = miles
        self.fields["distance"].label = _("Distancia (millas)") if miles else _("Distancia (km)")
        self.fields["distance"].widget.attrs.update({"min": "0", "step": "0.1", "inputmode": "decimal"})
        for name in ("name", "when", "note"):
            self.fields[name].help_text = ""
        km = self.instance.distance_km
        if km is not None:
            self.fields["distance"].initial = (km / MILE if miles else km).quantize(Decimal("0.1"))

    def save(self, commit=True):
        event = super().save(commit=False)
        value = self.cleaned_data.get("distance")
        if "distance" in self.changed_data:
            event.distance_km = None if value is None else (value * MILE if self.miles else value).quantize(Decimal("0.1"))
        if commit:
            event.save()
        return event


EventFormSet = inlineformset_factory(Listing, ListingEvent, form=EventForm, extra=3, max_num=40, can_delete=True)


class SetupForm(SetPasswordForm):
    """El organizador crea su contraseña desde el enlace del correo de bienvenida y acepta las normas."""

    accept = forms.BooleanField(label="", required=True, error_messages={
        "required": _("Para usar tu cuenta debes aceptar las Normas para one loft y clubes.")})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = _("Contraseña")
        self.fields["new_password1"].help_text = _("10 caracteres o más, que no sea fácil de adivinar.")
        self.fields["new_password2"].label = _("Repite la contraseña")
        self.fields["new_password2"].help_text = ""


class ResultsForm(forms.Form):
    """Los resultados de una carrera: un archivo de Excel o CSV con el puesto y la anilla de cada paloma."""

    race_name = forms.CharField(label=_("Carrera"), max_length=120,
                                help_text=_("Como la conocen los palomeros: «Final 350 millas», «Hot spot 2»…"))
    race_date = forms.DateField(label=_("Fecha de la carrera"),
                                widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    tier = forms.ChoiceField(label=_("Tipo"), choices=ResultsUpload.Tier.choices[:3])
    distance = forms.DecimalField(label=_("Distancia"), min_value=1, max_digits=7, decimal_places=1)
    release_point = forms.CharField(label=_("Punto de suelta"), max_length=120,
                                    help_text=_("La ciudad o el lugar desde donde se soltaron las palomas."))
    birds_sent = forms.IntegerField(label=_("Palomas enviadas"), min_value=1, max_value=100000,
                                    help_text=_("Las que salieron en la suelta, no solo las que llegaron."))
    temperature = forms.DecimalField(label=_("Temperatura (opcional)"), required=False, min_value=-40,
                                     max_value=130, max_digits=4, decimal_places=1)
    conditions = forms.CharField(label=_("Otros datos (opcional)"), required=False, max_length=300,
                                 help_text=_("Viento, clima, hora de la suelta o lo que quieras anotar."))
    file = forms.FileField(label=_("Archivo de resultados"),
                           widget=forms.ClearableFileInput(attrs={"accept": ".xlsx,.csv,.txt"}),
                           help_text=_("Excel (.xlsx) o CSV, un archivo por carrera. Necesita una columna con el "
                                       "puesto y otra con la anilla; el nombre de la paloma y el palomar son "
                                       "opcionales."))
    declare = forms.BooleanField(label="", required=True, error_messages={
        "required": _("Marca la casilla para confirmar que son los resultados oficiales.")})

    def __init__(self, *args, listing, **kwargs):
        super().__init__(*args, **kwargs)
        self.listing, self.miles = listing, listing.profile.miles
        self.fields["distance"].label = _("Distancia (millas)") if self.miles else _("Distancia (km)")
        self.fields["distance"].widget.attrs.update({"step": "0.1", "inputmode": "decimal"})
        self.fields["temperature"].label = (_("Temperatura en °F (opcional)") if self.miles
                                            else _("Temperatura en °C (opcional)"))
        self.fields["temperature"].widget.attrs.update({"step": "1", "inputmode": "decimal"})
        if not listing.is_one_loft:
            self.fields["tier"].choices = [ResultsUpload.Tier.choices[2], ResultsUpload.Tier.choices[3]]
        self.rows, self.data_bytes = 0, b""

    def clean_race_date(self):
        day = self.cleaned_data["race_date"]
        if day > timezone.localdate():
            raise forms.ValidationError(_("La carrera todavía no se corrió."))
        if day.year < 1990:
            raise forms.ValidationError(_("Revisa el año de la carrera."))
        return day

    def clean_distance(self):
        value = self.cleaned_data["distance"]
        km = (value * MILE if self.miles else value).quantize(Decimal("0.1"))
        if float(km) < settings.RACE_MIN_DISTANCE_KM:
            raise forms.ValidationError(_("Solo cuentan las carreras de 100 millas (161 km) o más. Los "
                                          "entrenamientos no se suben."))
        return km

    def clean_temperature(self):
        value = self.cleaned_data.get("temperature")
        if value is None:
            return None
        celsius = (value - 32) * 5 / 9 if self.miles else value
        if not -30 <= celsius <= 55:
            raise forms.ValidationError(_("Revisa la temperatura."))
        return celsius.quantize(Decimal("0.1"))

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if extension_of(upload.name) == ".xls":
            raise forms.ValidationError(_("Ese es el formato antiguo de Excel. Guárdalo como .xlsx o como CSV y "
                                          "súbelo de nuevo."))
        if extension_of(upload.name) not in EXTENSIONS:
            raise forms.ValidationError(_("Sube un archivo de Excel (.xlsx) o CSV."))
        if upload.size > settings.DIRECTORY_RESULTS_MAX_MB * 1024 * 1024:
            raise forms.ValidationError(_("El archivo pesa más de %(mb)s MB.") % {"mb": settings.DIRECTORY_RESULTS_MAX_MB})
        self.data_bytes = upload.read()
        try:
            rows = read_rows(self.data_bytes, upload.name)
        except UnreadableFile:
            raise forms.ValidationError(_("No pudimos abrir el archivo. Guárdalo como .xlsx o como CSV y súbelo de "
                                          "nuevo."))
        if not rows:
            raise forms.ValidationError(_("No encontramos una columna de anilla. La primera fila de la tabla debe "
                                          "llevar los títulos: puesto, anilla, paloma y palomar."))
        self.rows = len(rows)
        return upload

    def clean(self):
        data = super().clean()
        sent = data.get("birds_sent")
        if sent and self.rows and self.rows > sent:
            self.add_error("birds_sent", _("El archivo trae %(rows)s palomas: las enviadas no pueden ser menos.")
                           % {"rows": self.rows})
        if uploads_today(self.listing) >= settings.DIRECTORY_RESULTS_PER_DAY:
            raise forms.ValidationError(_("Ya subiste muchos archivos hoy. Sigue mañana o escríbenos."))
        return data


class EntriesForm(forms.Form):
    """La lista de inscritos de un one loft: un Excel o CSV con la anilla (y el palomar, si lo tiene)."""

    season = forms.IntegerField(label=_("Temporada"), min_value=2000, max_value=2100)
    file = forms.FileField(label=_("Lista de inscritos"),
                           widget=forms.ClearableFileInput(attrs={"accept": ".xlsx,.csv,.txt"}),
                           help_text=_("Excel (.xlsx) o CSV con una columna de anilla y, si la tienes, otra con el "
                                       "palomar. Solo guardamos esas dos columnas."))
    declare = forms.BooleanField(label="", required=True, error_messages={
        "required": _("Marca la casilla para confirmar que puedes compartir la lista.")})

    def __init__(self, *args, listing, **kwargs):
        super().__init__(*args, **kwargs)
        self.listing, self.parsed = listing, []
        self.fields["season"].initial = listing.season

    def clean_file(self):
        from directory.entries import lists_today

        upload = self.cleaned_data["file"]
        if extension_of(upload.name) not in EXTENSIONS:
            raise forms.ValidationError(_("Sube un archivo de Excel (.xlsx) o CSV."))
        if upload.size > settings.DIRECTORY_RESULTS_MAX_MB * 1024 * 1024:
            raise forms.ValidationError(_("El archivo pesa más de %(mb)s MB.") % {"mb": settings.DIRECTORY_RESULTS_MAX_MB})
        try:
            rows = read_rows(upload.read(), upload.name)
        except UnreadableFile:
            raise forms.ValidationError(_("No pudimos abrir el archivo. Guárdalo como .xlsx o como CSV y súbelo de "
                                          "nuevo."))
        if not rows:
            raise forms.ValidationError(_("No encontramos una columna de anilla. La primera fila debe llevar los "
                                          "títulos: anilla y palomar."))
        if len(rows) > settings.DIRECTORY_ENTRIES_MAX_ROWS:
            raise forms.ValidationError(_("La lista tiene más de %(n)s palomas. Escríbenos y la cargamos nosotros.")
                                        % {"n": settings.DIRECTORY_ENTRIES_MAX_ROWS})
        if lists_today(self.listing) >= settings.DIRECTORY_ENTRIES_PER_DAY:
            raise forms.ValidationError(_("Ya subiste muchas listas hoy. Sigue mañana o escríbenos."))
        self.parsed = rows
        return upload


class ClaimForm(forms.Form):
    """El organizador de una ficha sin email de contacto escribe el suyo para recibir su usuario."""

    email = forms.EmailField(label=_("Email del one loft o del club"),
                             help_text=_("Será tu usuario. Ahí te enviamos el enlace para crear la contraseña."))

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()
