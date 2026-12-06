from django.contrib import admin, messages
from django.utils.html import format_html_join

from core.admin_mixins import LargeTableAdminMixin, LedgerAdminMixin

from .models import PolicyAcceptance, PolicyVersion
from .services import new_draft_from, publish


@admin.register(PolicyVersion)
class PolicyVersionAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("kind", "version", "effective_date", "requires_acceptance", "published_at", "pending_placeholders")
    list_filter = ("kind", "requires_acceptance")
    search_fields = ("title_es", "title_en", "body_es")
    actions = ("publish_selected", "new_version")
    readonly_fields = ("placeholders_list", "published_at", "published_by", "created_at")
    fieldsets = (
        (None, {"fields": ("kind", "version", "effective_date", "requires_acceptance")}),
        ("Español", {"fields": ("title_es", "body_es", "change_note_es")}),
        ("English", {"fields": ("title_en", "body_en", "change_note_en")}),
        ("Pendiente de completar", {"fields": ("placeholders_list",)}),
        ("Publicación", {"fields": ("published_at", "published_by", "created_at")}),
    )

    @admin.display(description="datos por completar")
    def pending_placeholders(self, obj):
        return len(obj.placeholders()) or "—"

    @admin.display(description="campos entre corchetes")
    def placeholders_list(self, obj):
        items = obj.placeholders() if obj and obj.pk else []
        if not items:
            return "Ninguno"
        return format_html_join("", "<div>{}</div>", ((p,) for p in items))

    def has_change_permission(self, request, obj=None):
        if obj and obj.is_published:
            return False  # Publicada = solo lectura. Para cambiarla, crea una versión nueva.
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.is_published:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(description="Publicar las versiones seleccionadas")
    def publish_selected(self, request, queryset):
        done = 0
        for policy in queryset.filter(published_at__isnull=True):
            publish(policy, by=request.user)
            done += 1
        self.message_user(request, f"{done} versiones publicadas y selladas en el registro.", messages.SUCCESS)

    @admin.action(description="Crear una versión nueva a partir de la seleccionada")
    def new_version(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Selecciona una sola versión.", messages.WARNING)
            return
        draft = new_draft_from(queryset.first())
        self._ledger(request, "admin.create", draft, f"Admin creó el borrador {draft}")
        self.message_user(request, f"Borrador {draft} creado. Edítalo y publícalo cuando esté listo.", messages.SUCCESS)


@admin.register(PolicyAcceptance)
class PolicyAcceptanceAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    list_display = ("user", "policy", "accepted_at", "ip_address")
    list_filter = ("policy__kind",)
    search_fields = ("=user__email",)
    list_select_related = ("user", "policy")
    readonly_fields = [f.name for f in PolicyAcceptance._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
