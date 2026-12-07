from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.html import format_html

from core.admin_mixins import LedgerAdminMixin

from .models import SecurityEvent, User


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


@admin.register(User)
class UserAdmin(LedgerAdminMixin, BaseUserAdmin):
    form = LoftUserChangeForm
    add_form = LoftUserCreationForm
    ordering = ("-date_joined",)
    list_display = ("email", "name", "loft_name", "country", "credits", "status", "strikes", "is_staff", "date_joined")
    list_filter = ("status", "role", "email_verified", "marketing_opt_in", "is_staff", "is_active")
    search_fields = ("email", "name", "loft_name", "=referral_code")
    readonly_fields = ("date_joined", "last_login", "credits_box", "referral_code", "referrals_count")
    raw_id_fields = ("referred_by",)
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Perfil", {"fields": ("name", "loft_name", "country", "role")}),
        ("Estado de la cuenta", {"fields": ("status", "strikes", "is_active", "email_verified")}),
        ("Créditos", {"fields": ("credits_box",)}),
        ("Invitaciones", {"fields": ("referral_code", "referred_by", "referrals_count")}),
        ("Subidas y avisos", {"fields": ("upload_blocked_until", "upload_blocks", "marketing_opt_in", "language")}),
        ("Permisos", {"classes": ("collapse",), "fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Fechas", {"fields": ("date_joined", "last_login")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "name", "loft_name", "country", "role", "password1", "password2")}),
    )
    actions = ("reactivate", "send_to_review", "suspend")

    @admin.display(description="cuentas que invitó")
    def referrals_count(self, obj):
        return obj.referrals.count() if obj.pk else 0

    # ------------------------------------------------------------ créditos
    @admin.display(description="saldo")
    def credits_box(self, obj):
        if not obj.pk:
            return "—"
        return format_html('<strong>{} créditos</strong> &nbsp; <a class="button" href="{}">Agregar o quitar</a>'
                           ' &nbsp; <a href="{}?user__id__exact={}">Ver movimientos</a>',
                           obj.credits, reverse("admin:accounts_user_credits", args=[obj.pk]),
                           reverse("admin:credits_credittransaction_changelist"), obj.pk)

    def get_urls(self):
        custom = [path("<int:user_id>/creditos/", self.admin_site.admin_view(self.credits_view),
                       name="accounts_user_credits")]
        return custom + super().get_urls()

    def credits_view(self, request, user_id):
        from credits import services
        from credits.models import CreditTransaction

        if not request.user.is_superuser:
            raise PermissionDenied
        account = get_object_or_404(User, pk=user_id)
        form = CreditAdjustForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            amount, note = form.cleaned_data["amount"], form.cleaned_data["note"]
            try:
                if form.cleaned_data["operation"] == "add":
                    services.add(account, amount, CreditTransaction.Kind.ADMIN, note=note, by=request.user)
                    self.message_user(request, f"{amount} créditos agregados. Saldo: {account.credits}.", messages.SUCCESS)
                else:
                    services.remove(account, amount, note=note, by=request.user)
                    self.message_user(request, f"{amount} créditos quitados. Saldo: {account.credits}.", messages.SUCCESS)
            except services.CreditError as exc:
                self.message_user(request, str(exc), messages.ERROR)
            return redirect(reverse("admin:accounts_user_credits", args=[account.pk]))
        context = {
            **self.admin_site.each_context(request),
            "title": f"Créditos de {account}",
            "account": account,
            "form": form,
            "movements": CreditTransaction.objects.filter(user=account).select_related("created_by")[:30],
            "opts": self.model._meta,
        }
        return render(request, "admin/accounts/user/credits.html", context)

    def _set_status(self, request, queryset, status, reset_strikes=False):
        for user in queryset:
            old = user.get_status_display()
            user.status = status
            if reset_strikes:
                user.strikes = 0
                user.upload_blocks = 0
                user.upload_blocked_until = None
            user.save(update_fields=["status", "strikes", "upload_blocks", "upload_blocked_until"])
            self._ledger(request, "admin.account_status", user, f"Admin cambió la cuenta «{user}»: {old} → {user.get_status_display()}")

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
