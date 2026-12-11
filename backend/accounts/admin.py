from urllib.parse import urlencode

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.html import format_html

from core.admin_mixins import LargeTableAdminMixin, LedgerAdminMixin
from notify import emails
from notify.services import notify

from . import activity
from .models import SearchLog, SecurityEvent, User, normalize_phone

# Con menos cifras, un número de teléfono coincide con media base de datos.
PHONE_SEARCH_MIN_DIGITS = 4
WRONG_PASSWORD_WAIT_SECONDS = 15 * 60


class LoftUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email", "name", "loft_name", "country", "role")


class LoftUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


class CreditAdjustForm(forms.Form):
    operation = forms.ChoiceField(label="Operación", choices=(("add", "Agregar créditos"), ("remove", "Quitar créditos")))
    amount = forms.IntegerField(label="Cantidad", min_value=1, max_value=10_000)
    note = forms.CharField(label="Motivo", max_length=300,
                           help_text="Queda en el historial de la cuenta y en el registro. Ej.: «Pago por Zelle 12/12».")
    password = forms.CharField(label="Tu contraseña", strip=False,
                               widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
                               help_text="La de tu cuenta de administrador. Se pide en cada ajuste: si alguien usa "
                                         "tu sesión abierta, sin ella no puede poner créditos.")


@admin.register(User)
class UserAdmin(LedgerAdminMixin, BaseUserAdmin):
    form = LoftUserChangeForm
    add_form = LoftUserCreationForm
    ordering = ("-date_joined",)
    # Saldo y botones justo después del email: en el teléfono se ven sin deslizar la tabla.
    list_display = ("email", "credits", "shortcuts", "loft_name", "phone", "name", "country", "status", "strikes",
                    "is_staff", "date_joined")
    list_filter = ("status", "role", "email_verified", "marketing_opt_in", "is_staff", "is_active")
    search_fields = ("email", "name", "loft_name", "phone", "=referral_code")
    search_help_text = "Email, nombre, palomar o teléfono (el teléfono, con o sin espacios, guiones o prefijo)."
    readonly_fields = ("date_joined", "last_login", "credits_box", "referral_code", "referrals_count")
    raw_id_fields = ("referred_by",)
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Perfil", {"fields": ("name", "loft_name", "phone", "country", "role")}),
        ("Estado de la cuenta", {"fields": ("status", "strikes", "is_active", "email_verified")}),
        ("Créditos y actividad", {"fields": ("credits_box",)}),
        ("Invitaciones", {"fields": ("referral_code", "referred_by", "referrals_count")}),
        ("Subidas y avisos", {"fields": ("upload_blocked_until", "upload_blocks", "marketing_opt_in", "language")}),
        ("Permisos", {"classes": ("collapse",), "fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Fechas", {"fields": ("date_joined", "last_login")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "name", "loft_name", "country", "role", "password1", "password2")}),
    )
    actions = ("reactivate", "send_to_review", "suspend")

    def get_search_results(self, request, queryset, search_term):
        """Además de la búsqueda normal, encuentra el teléfono aunque se escriba con espacios, guiones o paréntesis."""
        results, may_have_duplicates = super().get_search_results(request, queryset, search_term)
        digits = normalize_phone(search_term).lstrip("+")
        looks_like_phone = digits and not any(ch.isalpha() or ch == "@" for ch in search_term)
        if looks_like_phone and len(digits) >= PHONE_SEARCH_MIN_DIGITS:
            results = results | queryset.filter(phone__contains=digits)
        return results, may_have_duplicates

    @admin.display(description="cuentas que invitó")
    def referrals_count(self, obj):
        return obj.referrals.count() if obj.pk else 0

    # ------------------------------------------------------------ créditos
    @admin.display(description="ver")
    def shortcuts(self, obj):
        return format_html('<a class="lp-mini" href="{}">Créditos</a> <a class="lp-mini" href="{}">Actividad</a>',
                           reverse("admin:accounts_user_credits", args=[obj.pk]),
                           reverse("admin:accounts_user_activity", args=[obj.pk]))

    @admin.display(description="saldo")
    def credits_box(self, obj):
        if not obj.pk:
            return "—"
        return format_html('<strong>{} créditos</strong> &nbsp; <a class="button" href="{}">Agregar o quitar</a>'
                           ' &nbsp; <a class="button" href="{}">Ver toda su actividad</a>'
                           ' &nbsp; <a href="{}?user__id__exact={}">Ver movimientos</a>',
                           obj.credits, reverse("admin:accounts_user_credits", args=[obj.pk]),
                           reverse("admin:accounts_user_activity", args=[obj.pk]),
                           reverse("admin:credits_credittransaction_changelist"), obj.pk)

    def get_urls(self):
        custom = [
            path("<int:user_id>/creditos/", self.admin_site.admin_view(self.credits_view), name="accounts_user_credits"),
            path("<int:user_id>/actividad/", self.admin_site.admin_view(self.activity_view),
                 name="accounts_user_activity"),
        ]
        return custom + super().get_urls()

    def _credit_guard(self, request, account, password):
        """Lo que se comprueba antes de tocar un saldo. Devuelve el motivo del rechazo, o "" si puede seguir."""
        from web import throttle

        who = str(request.user.pk)
        if throttle.is_blocked("admin_credit_password", who, settings.LOGIN_ATTEMPTS_LIMIT):
            return "Demasiadas contraseñas incorrectas. Espera 15 minutos."
        if not request.user.check_password(password):
            throttle.hit("admin_credit_password", who, WRONG_PASSWORD_WAIT_SECONDS)
            SecurityEvent.objects.create(
                user=request.user, kind=SecurityEvent.Kind.ADMIN_PASSWORD,
                detail=f"Intento de ajustar los créditos de {account.email} desde {throttle.client_ip(request)}"[:300])
            return "La contraseña no es correcta. No se cambió nada."
        throttle.reset("admin_credit_password", who)
        if throttle.is_blocked("admin_credit", who, settings.ADMIN_CREDIT_ADJUSTS_PER_HOUR):
            return (f"Ya hiciste {settings.ADMIN_CREDIT_ADJUSTS_PER_HOUR} ajustes en la última hora. "
                    "Espera un poco (el límite es ADMIN_CREDIT_ADJUSTS_PER_HOUR).")
        throttle.hit("admin_credit", who, 60 * 60)
        return ""

    def credits_view(self, request, user_id):
        from credits import services
        from credits.models import CreditTransaction

        if not request.user.is_superuser:
            raise PermissionDenied
        account = get_object_or_404(User, pk=user_id)
        form = CreditAdjustForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            amount, note = form.cleaned_data["amount"], form.cleaned_data["note"]
            here = redirect(reverse("admin:accounts_user_credits", args=[account.pk]))
            refused = self._credit_guard(request, account, form.cleaned_data["password"])
            if refused:
                self.message_user(request, refused, messages.ERROR)
                return here
            try:
                if form.cleaned_data["operation"] == "add":
                    services.add(account, amount, CreditTransaction.Kind.ADMIN, note=note, by=request.user)
                    notify(account, lambda: emails.credits_added(amount, account.credits), url="/cuenta/creditos/",
                           email=True, button=emails.BUTTON_CREDITS)
                    self.message_user(request, f"{amount} créditos agregados. Saldo: {account.credits}. "
                                               "Se le avisó por email.", messages.SUCCESS)
                else:
                    services.remove(account, amount, note=note, by=request.user)
                    notify(account, lambda: emails.credits_removed(amount, account.credits), url="/cuenta/creditos/",
                           email=True, button=emails.BUTTON_CREDITS)
                    self.message_user(request, f"{amount} créditos quitados. Saldo: {account.credits}. "
                                               "Se le avisó por email.", messages.SUCCESS)
            except services.CreditError as exc:
                self.message_user(request, str(exc), messages.ERROR)
            return here
        context = {
            **self.admin_site.each_context(request),
            "title": f"Créditos de {account}",
            "account": account,
            "form": form,
            "movements": CreditTransaction.objects.filter(user=account).select_related("created_by")[:30],
            "opts": self.model._meta,
        }
        return render(request, "admin/accounts/user/credits.html", context)

    # ------------------------------------------------------------ actividad
    def activity_view(self, request, user_id):
        """Todo lo que hizo una cuenta, por fecha. Solo lectura y solo para el administrador."""
        if not request.user.is_superuser:
            raise PermissionDenied
        account = get_object_or_404(User, pk=user_id)
        group = request.GET.get("ver") or "todo"
        if group not in dict(activity.GROUPS):
            group = "todo"
        before = parse_datetime(request.GET.get("antes") or "")
        if before is not None and timezone.is_naive(before):
            before = timezone.make_aware(before)
        rows, following = activity.timeline(account, group, before)
        here = reverse("admin:accounts_user_activity", args=[account.pk])
        context = {
            **self.admin_site.each_context(request),
            "title": f"Actividad de {account}",
            "account": account,
            "summary": activity.summary(account),
            "rows": rows,
            "group": group,
            "tabs": [{"key": key, "label": label, "url": f"{here}?{urlencode({'ver': key})}"}
                     for key, label in activity.GROUPS],
            "older_url": f"{here}?{urlencode({'ver': group, 'antes': following.isoformat()})}" if following else "",
            "first_page": before is None,
            "opts": self.model._meta,
        }
        return render(request, "admin/accounts/user/activity.html", context)

    @staticmethod
    def _announce_status(user, old_status):
        """Avisa a la cuenta (web y email) cuando el administrador le cambia el estado."""
        if user.status == old_status:
            return
        make = {User.Status.ACTIVE: emails.account_reactivated, User.Status.REVIEW: emails.account_in_review,
                User.Status.SUSPENDED: emails.account_suspended}.get(user.status)
        if make:
            notify(user, make, url="/cuenta/", email=True)

    def save_model(self, request, obj, form, change):
        old_status = User.objects.filter(pk=obj.pk).values_list("status", flat=True).first() if change else None
        super().save_model(request, obj, form, change)
        if change:
            self._announce_status(obj, old_status)

    def _set_status(self, request, queryset, status, reset_strikes=False):
        for user in queryset:
            old_status, old = user.status, user.get_status_display()
            user.status = status
            if reset_strikes:
                user.strikes = 0
                user.upload_blocks = 0
                user.upload_blocked_until = None
            user.save(update_fields=["status", "strikes", "upload_blocks", "upload_blocked_until"])
            self._ledger(request, "admin.account_status", user, f"Admin cambió la cuenta «{user}»: {old} → {user.get_status_display()}")
            self._announce_status(user, old_status)

    @admin.action(description="Reactivar (y poner conflictos a 0)")
    def reactivate(self, request, queryset):
        self._set_status(request, queryset, User.Status.ACTIVE, reset_strikes=True)

    @admin.action(description="Pasar a revisión")
    def send_to_review(self, request, queryset):
        self._set_status(request, queryset, User.Status.REVIEW)

    @admin.action(description="Suspender")
    def suspend(self, request, queryset):
        self._set_status(request, queryset, User.Status.SUSPENDED)


@admin.register(SecurityEvent)
class SecurityEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "kind", "detail")
    list_filter = ("kind",)
    search_fields = ("=user__email",)
    list_select_related = ("user",)
    show_full_result_count = False

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SearchLog)
class SearchLogAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    """Las búsquedas de todas las cuentas. Las de una sola se ven mejor en su página de actividad."""

    list_display = ("created_at", "account", "query", "filters", "selected", "source")
    list_filter = ("source",)
    search_fields = ("=user__email", "user__loft_name", "query", "=selected")
    list_select_related = ("user",)
    raw_id_fields = ("user",)
    date_hierarchy = "created_at"

    @admin.display(description="cuenta", ordering="user__email")
    def account(self, obj):
        return format_html('<a href="{}">{}</a>', reverse("admin:accounts_user_activity", args=[obj.user_id]), obj.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
