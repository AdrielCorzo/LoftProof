"""Créditos en el panel: movimientos, créditos puestos a mano, compras, informaciones desbloqueadas y
pedigríes descargados.
Todo es de solo lectura: los créditos se suman o se quitan desde la ficha de la cuenta
(botón «Créditos»), para que cada cambio quede con su motivo y en el registro."""
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from core.admin_mixins import LargeTableAdminMixin

from .models import CreditTransaction, ManualAdjustment, PedigreeDownload, PigeonAccess, Purchase


class ReadOnlyAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def _user_link(user):
    return format_html('<a href="{}">{}</a>', reverse("admin:accounts_user_change", args=[user.pk]), user)


@admin.register(CreditTransaction)
class CreditTransactionAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "account", "amount", "balance_after", "kind", "note", "created_by")
    list_filter = ("kind",)
    search_fields = ("=user__email", "user__loft_name", "user__phone", "=reference", "note")
    list_select_related = ("user", "created_by")
    raw_id_fields = ("user", "pigeon", "created_by")
    date_hierarchy = "created_at"

    @admin.display(description="cuenta", ordering="user__email")
    def account(self, obj):
        return _user_link(obj.user)


class DirectionFilter(admin.SimpleListFilter):
    title = "operación"
    parameter_name = "op"

    def lookups(self, request, model_admin):
        return (("add", "Créditos agregados"), ("remove", "Créditos quitados"))

    def queryset(self, request, queryset):
        if self.value() == "add":
            return queryset.filter(amount__gt=0)
        if self.value() == "remove":
            return queryset.filter(amount__lt=0)
        return queryset


@admin.register(ManualAdjustment)
class ManualAdjustmentAdmin(ReadOnlyAdmin):
    """El registro de los créditos que el administrador puso o quitó a mano: a quién, cuántos, cuándo,
    por qué y quién lo hizo. No se puede editar ni borrar."""

    list_display = ("created_at", "account", "amount", "balance_after", "note", "created_by")
    list_filter = (DirectionFilter,)
    search_fields = ("user__email", "user__loft_name", "user__name", "user__phone", "note")
    search_help_text = "Email, palomar, nombre o teléfono de la cuenta, o el motivo."
    list_select_related = ("user", "created_by")
    raw_id_fields = ("user", "pigeon", "created_by")
    date_hierarchy = "created_at"

    def get_queryset(self, request):
        return super().get_queryset(request).filter(kind=CreditTransaction.Kind.ADMIN)

    @admin.display(description="cuenta", ordering="user__email")
    def account(self, obj):
        return format_html('<a href="{}">{}</a>', reverse("admin:accounts_user_credits", args=[obj.user_id]), obj.user)


@admin.register(Purchase)
class PurchaseAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "account", "credits", "amount", "status", "paid_at")
    list_filter = ("status",)
    search_fields = ("=user__email", "=stripe_session")
    list_select_related = ("user",)

    @admin.display(description="cuenta", ordering="user__email")
    def account(self, obj):
        return _user_link(obj.user)

    @admin.display(description="importe")
    def amount(self, obj):
        return f"${obj.amount_cents / 100:,.2f}"


@admin.register(PigeonAccess)
class PigeonAccessAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "user", "pigeon", "expires_at")
    search_fields = ("=user__email", "=pigeon__ring")
    list_select_related = ("user", "pigeon")
    raw_id_fields = ("user", "pigeon")


@admin.register(PedigreeDownload)
class PedigreeDownloadAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "code", "user", "pigeon", "language")
    search_fields = ("=code", "=user__email", "=pigeon__ring")
    list_select_related = ("user", "pigeon")
    raw_id_fields = ("user", "pigeon")
    exclude = ("snapshot",)
    readonly_fields = ("fingerprint", "public_link")

    @admin.display(description="página de verificación")
    def public_link(self, obj):
        url = reverse("web:verify_pedigree", args=[obj.code])
        return format_html('<a href="{}" target="_blank" rel="noopener">{}</a>', url, url)
