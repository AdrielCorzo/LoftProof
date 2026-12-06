from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import path, reverse

from core.admin_mixins import LargeTableAdminMixin

from .models import LedgerEntry
from .services import redact, verify_chain


@admin.register(LedgerEntry)
class LedgerEntryAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    change_list_template = "admin/ledger/ledgerentry/change_list.html"
    list_display = ("id", "created_at", "actor_label", "action", "short_summary", "short_hash", "redacted")
    list_filter = ("action", "redacted")
    search_fields = ("=hash", "=object_id", "summary", "actor_label")
    date_hierarchy = "created_at"
    actions = ("redact_selected",)
    readonly_fields = [f.name for f in LedgerEntry._meta.fields]

    @admin.display(description="resumen")
    def short_summary(self, obj):
        return obj.summary if len(obj.summary) <= 90 else obj.summary[:89] + "…"

    @admin.display(description="huella")
    def short_hash(self, obj):
        return obj.hash[:12]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not request.user.is_superuser:
            actions.pop("redact_selected", None)
        return actions

    @admin.action(description="Anonimizar datos personales (no rompe la cadena)")
    def redact_selected(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(request, "Solo un superusuario puede anonimizar.", messages.ERROR)
            return
        count = 0
        for entry in queryset:
            if not entry.redacted:
                redact(entry)
                count += 1
        self.message_user(request, f"{count} entradas anonimizadas.", messages.SUCCESS)

    def get_urls(self):
        custom = [
            path("verificar/", self.admin_site.admin_view(self.verify_view), name="ledger_ledgerentry_verify"),
        ]
        return custom + super().get_urls()

    def verify_view(self, request):
        report = verify_chain()
        if report.ok:
            self.message_user(request, f"Registro íntegro: {report.checked} entradas verificadas.", messages.SUCCESS)
        else:
            self.message_user(
                request,
                f"Registro alterado en la entrada #{report.first_bad_id} ({report.reason}).",
                messages.ERROR,
            )
        return redirect(reverse("admin:ledger_ledgerentry_changelist"))
