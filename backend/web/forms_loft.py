"""Formularios del palomar por años, de las notas, de la revisión de fotos de registros y de «Emparejar»."""
from django import forms
from django.forms import formset_factory
from django.utils.translation import gettext_lazy as _

from loft.models import PigeonNote, SeasonBird
from loft.services import split_rings
from pigeons.rings import MAX_RING_LENGTH, is_ring, ring_key, tidy_ring

SEX_CHOICES = [("", _("Sin indicar")), ("M", _("Macho")), ("H", _("Hembra"))]
ATTEST_ERROR = {"required": _("Marca la casilla para confirmar.")}


def ring_input(field):
    field.widget.attrs.update({"autocomplete": "off", "autocapitalize": "characters", "spellcheck": "false",
                               "placeholder": _("Anilla")})
    return field


def checked_ring(value, required=True):
    value = (value or "").strip()
    if not value:
        if required:
            raise forms.ValidationError(_("Escribe la anilla."))
        return ""
    if not is_ring(value):
        raise forms.ValidationError(_("Esto no parece una anilla: tiene que llevar algún número."))
    return tidy_ring(value)


class YearForm(forms.Form):
    year = forms.IntegerField(label=_("Año"), min_value=1950, max_value=2100)


class AttestMixin(forms.Form):
    attest = forms.BooleanField(required=True, label="", error_messages=ATTEST_ERROR)


class BirdForm(AttestMixin):
    ring = forms.CharField(label=_("Anilla"), max_length=MAX_RING_LENGTH)
    name = forms.CharField(label=_("Nombre"), max_length=120, required=False)
    sex = forms.ChoiceField(label=_("Sexo"), choices=SEX_CHOICES, required=False)
    category = forms.ChoiceField(label=_("Apartado"), choices=[
        (SeasonBird.Category.LOFT, _("Del palomar")), (SeasonBird.Category.OTHER, _("Otra"))])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ring_input(self.fields["ring"])

    def clean_ring(self):
        return checked_ring(self.cleaned_data.get("ring"))


def region_choices(regions):
    """Las regiones agrupadas por continente, para un desplegable con <optgroup>."""
    from pigeons.models import Region

    return [(str(label), [(r.code, r.name) for r in rows]) for label, rows in Region.grouped(regions)]


class PairForm(AttestMixin):
    number = forms.IntegerField(label=_("Número"), min_value=1, max_value=9999)
    sire = forms.CharField(label=_("Macho (padre)"), max_length=40)
    dam = forms.CharField(label=_("Hembra (madre)"), max_length=40)
    region = forms.ChoiceField(label=_("Región donde vuelan sus pichones"), required=False)

    def __init__(self, *args, **kwargs):
        from pigeons.models import Region

        super().__init__(*args, **kwargs)
        ring_input(self.fields["sire"])
        ring_input(self.fields["dam"])
        self.regions = list(Region.available())
        self.fields["region"].choices = region_choices(self.regions)
        if self.regions and not self.initial.get("region"):
            self.initial["region"] = self.regions[0].code

    def clean_sire(self):
        return checked_ring(self.cleaned_data.get("sire"))

    def clean_dam(self):
        return checked_ring(self.cleaned_data.get("dam"))

    def clean(self):
        data = super().clean()
        if data.get("sire") and data.get("sire") == data.get("dam"):
            self.add_error("dam", _("El macho y la hembra no pueden ser la misma paloma."))
        return data


class RingSeriesForm(AttestMixin):
    prefix = forms.CharField(label=_("Principio de la anilla"), max_length=30,
                             help_text=_("Como va impreso, sin el número final. Por ejemplo: AU 2027 ARPU."))
    first = forms.IntegerField(label=_("Desde el número"), min_value=0, max_value=99999999)
    last = forms.IntegerField(label=_("Hasta el número"), min_value=0, max_value=99999999)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["prefix"].widget.attrs.update({"autocomplete": "off", "autocapitalize": "characters",
                                                   "spellcheck": "false", "placeholder": "AU 2027 ARPU"})
        for name in ("first", "last"):
            self.fields[name].widget.attrs.update({"inputmode": "numeric"})

    def clean(self):
        data = super().clean()
        if data.get("first") is not None and data.get("last") is not None and data["last"] < data["first"]:
            self.add_error("last", _("El último número tiene que ser igual o mayor que el primero."))
        return data


class YoungForm(AttestMixin):
    rings = forms.CharField(label=_("Anillas de los pichones"), max_length=1200,
                            help_text=_("Una o varias, separadas por comas o en líneas distintas."))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ring_input(self.fields["rings"])

    def clean_rings(self):
        rings, bad = [], []
        for raw in split_rings(self.cleaned_data.get("rings")):
            (rings if is_ring(raw) else bad).append(tidy_ring(raw))
        if bad:
            raise forms.ValidationError(_("No reconozco estas anillas: %(r)s") % {"r": ", ".join(bad[:5])})
        if not rings:
            raise forms.ValidationError(_("Escribe al menos una anilla."))
        if len(rings) > 40:
            raise forms.ValidationError(_("Como máximo 40 pichones a la vez."))
        return list({ring_key(r): r for r in rings}.values())


class NoteForm(forms.Form):
    category = forms.ChoiceField(label=_("Categoría"), choices=PigeonNote.Category.choices)
    happened_on = forms.DateField(label=_("Fecha"), required=False, widget=forms.DateInput(attrs={"type": "date"}))
    body = forms.CharField(label=_("Nota"), max_length=1000, required=False,
                           widget=forms.Textarea(attrs={"rows": 3, "placeholder": _("A quién, por cuánto, dónde… (solo la ves tú)")}))


class RecordPhotoForm(forms.Form):
    photo = forms.FileField(label=_("Foto de tus registros"),
                            widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))


# ------------------------------------------------------------ revisión de la foto
class PairRowForm(forms.Form):
    number = forms.IntegerField(label=_("Nº"), min_value=1, max_value=9999, required=False)
    sire = forms.CharField(label=_("Macho"), max_length=40, required=False)
    dam = forms.CharField(label=_("Hembra"), max_length=40, required=False)
    young = forms.CharField(label=_("Pichones"), max_length=1200, required=False,
                            widget=forms.Textarea(attrs={"rows": 2}))
    skip = forms.BooleanField(label=_("No guardar esta fila"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("sire", "dam", "young"):
            ring_input(self.fields[name])

    def is_blank(self):
        data = getattr(self, "cleaned_data", {})
        return not any((data.get(k) or "") for k in ("sire", "dam", "young")) and not data.get("number")

    def clean(self):
        data = super().clean()
        if data.get("skip") or self.is_blank():
            return data
        for key in ("sire", "dam"):
            try:
                data[key] = checked_ring(data.get(key))
            except forms.ValidationError as exc:
                self.add_error(key, exc)
        if data.get("sire") and data.get("sire") == data.get("dam"):
            self.add_error("dam", _("El macho y la hembra no pueden ser la misma paloma."))
        rings, bad = [], []
        for raw in split_rings(data.get("young")):
            (rings if is_ring(raw) else bad).append(tidy_ring(raw))
        if bad:
            self.add_error("young", _("No reconozco estas anillas: %(r)s") % {"r": ", ".join(bad[:5])})
        data["young_list"] = list({ring_key(r): r for r in rings}.values())[:40]
        return data


class BirdRowForm(forms.Form):
    ring = forms.CharField(label=_("Anilla"), max_length=MAX_RING_LENGTH, required=False)
    name = forms.CharField(label=_("Nombre"), max_length=120, required=False)
    sex = forms.ChoiceField(label=_("Sexo"), choices=SEX_CHOICES, required=False)
    category = forms.ChoiceField(label=_("Apartado"), choices=SeasonBird.Category.choices,
                                 initial=SeasonBird.Category.LOFT)
    skip = forms.BooleanField(label=_("No guardar esta fila"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ring_input(self.fields["ring"])

    def is_blank(self):
        data = getattr(self, "cleaned_data", {})
        return not (data.get("ring") or data.get("name"))

    def clean(self):
        data = super().clean()
        if data.get("skip") or self.is_blank():
            return data
        try:
            data["ring"] = checked_ring(data.get("ring"))
        except forms.ValidationError as exc:
            self.add_error("ring", exc)
        return data


PairRowFormSet = formset_factory(PairRowForm, extra=1, max_num=80, absolute_max=80)
BirdRowFormSet = formset_factory(BirdRowForm, extra=1, max_num=220, absolute_max=220)


class RecordConfirmForm(forms.Form):
    region = forms.ChoiceField(label=_("Región donde vuelan los pichones de estas parejas"), required=False)
    attest = forms.BooleanField(required=True, label="", error_messages={
        "required": _("Marca la casilla: comprueba cada dato con la foto antes de guardar.")})

    def __init__(self, *args, **kwargs):
        from pigeons.models import Region

        super().__init__(*args, **kwargs)
        self.regions = list(Region.available())
        self.fields["region"].choices = region_choices(self.regions)


class EditPigeonForm(forms.Form):
    name = forms.CharField(label=_("Nombre"), max_length=120, required=False)
    sex = forms.ChoiceField(label=_("Sexo"), choices=SEX_CHOICES, required=False)


class PairingForm(forms.Form):
    """Las dos anillas de «Emparejar». Con una sola se proponen parejas del palomar."""

    macho = forms.CharField(label=_("Macho"), max_length=MAX_RING_LENGTH, required=False)
    hembra = forms.CharField(label=_("Hembra"), max_length=MAX_RING_LENGTH, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ring_input(self.fields["macho"]).widget.attrs["list"] = "mis-machos"
        ring_input(self.fields["hembra"]).widget.attrs["list"] = "mis-hembras"

    def clean_macho(self):
        return checked_ring(self.cleaned_data.get("macho"), required=False)

    def clean_hembra(self):
        return checked_ring(self.cleaned_data.get("hembra"), required=False)
