from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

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


@admin.register(User)
class UserAdmin(LedgerAdminMixin, BaseUserAdmin):
    form = LoftUserChangeForm
    add_form = LoftUserCreationForm
    ordering = ("-date_joined",)
    list_display = ("email", "name", "loft_name", "country", "role", "status", "strikes", "is_staff", "date_joined")
    list_filter = ("status", "role", "email_verified", "marketing_opt_in", "is_staff", "is_active")
    search_fields = ("email", "name", "loft_name")
    readonly_fields = ("date_joined", "last_login")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Perfil", {"fields": ("name", "loft_name", "country", "role")}),
        ("Estado de la cuenta", {"fields": ("status", "strikes", "is_active", "email_verified")}),
        ("Subidas y avisos", {"fields": ("upload_blocked_until", "upload_blocks", "marketing_opt_in", "language")}),
        ("Permisos", {"classes": ("collapse",), "fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Fechas", {"fields": ("date_joined", "last_login")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "name", "loft_name", "country", "role", "password1", "password2")}),
    )
    actions = ("reactivate", "send_to_review", "suspend")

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
