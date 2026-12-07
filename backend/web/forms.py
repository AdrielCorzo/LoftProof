from django import forms
from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from pedigrees.models import POSITIONS
from pedigrees.messages import position_label
from pigeons.rings import normalize_ring

COUNTRIES = [
    ("US", _("Estados Unidos")), ("PR", _("Puerto Rico")), ("CU", _("Cuba")), ("MX", _("México")),
    ("ES", _("España")), ("BE", _("Bélgica")), ("NL", _("Países Bajos")), ("DE", _("Alemania")),
    ("GB", _("Reino Unido")), ("FR", _("Francia")), ("PL", _("Polonia")), ("PT", _("Portugal")),
    ("IT", _("Italia")), ("ZA", _("Sudáfrica")), ("CN", _("China")), ("TW", _("Taiwán")), ("OT", _("Otro país")),
]
ROLES = [(k, v) for k, v in [
    (User.Role.BREEDER, _("Criador")), (User.Role.RACER, _("Competidor")),
    (User.Role.ORGANIZER, _("Organizador de derby")), (User.Role.BUYER, _("Comprador")),
]]


class SignupForm(forms.Form):
    name = forms.CharField(label=_("Nombre"), max_length=120)
    loft_name = forms.CharField(label=_("Nombre del palomar"), max_length=120)
    email = forms.EmailField(label=_("Email"))
    country = forms.ChoiceField(label=_("País"), choices=COUNTRIES, initial="US")
    role = forms.ChoiceField(label=_("Uso principal"), choices=ROLES, initial=User.Role.BREEDER)
    password1 = forms.CharField(label=_("Contraseña"), widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
                                help_text=_("10 caracteres o más, que no sea fácil de adivinar."))
    password2 = forms.CharField(label=_("Repite la contraseña"),
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    invite_code = forms.CharField(label=_("Código de invitación (opcional)"), required=False, max_length=64,
                                  help_text=_("Si te invitó otro palomero, escribe su código."))
    marketing = forms.BooleanField(required=False, label=_("Quiero recibir novedades de LoftProof por email (opcional)."))
    accept = forms.BooleanField(label="", required=True, error_messages={
        "required": _("Para crear la cuenta debes aceptar los Términos de uso y confirmar que leíste la Política de privacidad.")})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update({"autocomplete": "email", "inputmode": "email"})
        self.fields["name"].widget.attrs["autocomplete"] = "name"
        self.fields["loft_name"].widget.attrs["autocomplete"] = "organization"
        self.fields["invite_code"].widget.attrs.update({"autocomplete": "off", "autocapitalize": "characters"})
        self.referrer = None
        if not settings.SIGNUP_OPEN:
            self.fields["invite_code"].label = _("Código de invitación")
            self.fields["invite_code"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError(_("Ya existe una cuenta con ese email. Inicia sesión."))
        return email

    def clean_invite_code(self):
        """Vale el código de un palomero con cuenta (le da créditos) o el código general del registro.
        Con el registro abierto se puede dejar vacío."""
        code = self.cleaned_data.get("invite_code", "").strip()
        if not code:
            if settings.SIGNUP_OPEN:
                return ""
            raise forms.ValidationError(_("El código de invitación no es válido."))
        if settings.SIGNUP_INVITE_CODE and constant_time_compare(code, settings.SIGNUP_INVITE_CODE):
            return code
        referrer = User.objects.filter(referral_code=code.upper(), is_active=True,
                                       status=User.Status.ACTIVE).first()
        if referrer is None:
            if settings.SIGNUP_OPEN:
                raise forms.ValidationError(_("No existe ese código de invitación. Revísalo o déjalo vacío."))
            raise forms.ValidationError(_("El código de invitación no es válido."))
        self.referrer = referrer
        return referrer.referral_code

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", _("Las contraseñas no coinciden."))
        elif p1:
            probe = User(email=data.get("email", ""), name=data.get("name", ""), loft_name=data.get("loft_name", ""))
            try:
                password_validation.validate_password(p1, probe)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return data


class LoginForm(AuthenticationForm):
    username = forms.EmailField(label=_("Email"), widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}))
    error_messages = {
        "invalid_login": _("Email o contraseña incorrectos."),
        "inactive": _("Esta cuenta está cerrada."),
    }


class ResetForm(PasswordResetForm):
    """Envía el enlace de contraseña con la plantilla de correo de LoftProof."""

    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email,
                  html_email_template_name=None):
        from notify.services import send_now

        path = reverse("web:password_reset_confirm", kwargs={"uidb64": context["uid"], "token": context["token"]})
        send_now(to_email, _("Restablece tu contraseña de LoftProof"),
                 _("Recibimos una solicitud para cambiar la contraseña de tu cuenta. El enlace caduca en 2 horas.\n\n"
                   "Si no fuiste tú, ignora este correo: tu contraseña no cambia."),
                 url=path, button=_("Elegir una contraseña nueva"))


class PhotoForm(forms.Form):
    photo = forms.FileField(label=_("Foto del pedigrí"),
                            widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))


class ReviewForm(forms.Form):
    """Paloma principal + hasta 14 antepasados + declaración de veracidad."""

    ring = forms.CharField(label=_("Anilla"), max_length=40)
    name = forms.CharField(label=_("Nombre"), max_length=120, required=False)
    sex = forms.ChoiceField(label=_("Sexo"), required=False,
                            choices=[("", _("Sin indicar")), ("M", _("Macho")), ("H", _("Hembra"))])
    year = forms.IntegerField(label=_("Año"), required=False, min_value=1950, max_value=2100)
    attest = forms.BooleanField(required=True, label="", error_messages={
        "required": _("Marca la casilla de declaración para continuar.")})

    def __init__(self, *args, low_confidence=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.low_confidence = set(low_confidence)
        for pos in POSITIONS:
            self.fields[f"ring_{pos}"] = forms.CharField(label=_("Anilla"), max_length=40, required=False)
            self.fields[f"name_{pos}"] = forms.CharField(label=_("Nombre"), max_length=120, required=False)
        for field in self.fields.values():
            if isinstance(field.widget, forms.TextInput):
                field.widget.attrs.setdefault("autocomplete", "off")
                field.widget.attrs.setdefault("spellcheck", "false")
        for key in ["ring"] + [f"ring_{p}" for p in POSITIONS]:
            self.fields[key].widget.attrs["autocapitalize"] = "characters"

    def positions(self):
        for pos in POSITIONS:
            yield {
                "pos": pos,
                "label": position_label(pos),
                "ring": self[f"ring_{pos}"],
                "name": self[f"name_{pos}"],
                "low": pos in self.low_confidence,
                "generation": len(pos),
            }

    def clean(self):
        data = super().clean()
        root = normalize_ring(data.get("ring", ""))
        if data.get("ring") and not root.ok:
            self.add_error("ring", _("No reconozco el formato de esta anilla (país-año-número)."))
        if not (data.get("ring_S") or "").strip() and not (data.get("ring_D") or "").strip():
            raise forms.ValidationError(_("Indica al menos el padre o la madre."))
        return data
