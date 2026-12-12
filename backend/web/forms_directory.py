"""Formulario con el que el organizador corrige y actualiza su ficha del directorio."""
from decimal import Decimal

from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from directory.models import Listing, ListingEvent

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
