from django.contrib import admin
from django.utils.html import format_html

from core.admin_mixins import LedgerAdminMixin

from .models import Dispute, PedigreeUpload


@admin.register(PedigreeUpload)
class PedigreeUploadAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("created_at", "root_ring", "user", "status", "ai_model", "ai_input_tokens", "ai_output_tokens")
    list_filter = ("status", "ai_used")
    search_fields = ("=user__email",)
    list_select_related = ("user",)
    readonly_fields = [f.name for f in PedigreeUpload._meta.fields] + ["photo_link"]
    exclude = ("photo",)

    @admin.display(description="anilla")
    def root_ring(self, obj):
        return (obj.root or {}).get("ring", "—")

    @admin.display(description="foto")
    def photo_link(self, obj):
        if not obj.photo:
            return "—"
        return format_html('<a href="/pedigri/{}/foto/" target="_blank" rel="noopener">Ver foto</a>', obj.public_id)

    def has_add_permission(self, request):
        return False


@admin.register(Dispute)
class DisputeAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("created_at", "pigeon", "position", "declared_ring", "kind", "status", "escalated", "case_link")
    list_filter = ("status", "kind", ("escalated_at", admin.EmptyFieldListFilter))
    search_fields = ("=pigeon__ring", "=declared_ring")
    list_select_related = ("pigeon",)
    autocomplete_fields = ("pigeon", "notify")
    readonly_fields = ("upload", "created_at", "issues", "notify_labels", "case_link")
    actions = ("mark_resolved", "mark_rejected")

    @admin.display(description="pidieron revisión", boolean=True)
    def escalated(self, obj):
        return obj.escalated_at is not None

    @admin.display(description="caso")
    def case_link(self, obj):
        if not obj.pk:
            return "—"
        return format_html('<a href="/caso/{}/">Abrir chat y decidir</a>', obj.pk)

    def _close(self, request, queryset, status):
        from django.utils import timezone

        for dispute in queryset.filter(status=Dispute.Status.OPEN):
            dispute.status = status
            dispute.resolved_at = timezone.now()
            dispute.save(update_fields=["status", "resolved_at"])
            self._ledger(request, "admin.dispute", dispute, f"Admin cerró la disputa «{dispute}»: {dispute.get_status_display()}")

    @admin.action(description="Marcar como resuelta")
    def mark_resolved(self, request, queryset):
        self._close(request, queryset, Dispute.Status.RESOLVED)

    @admin.action(description="Rechazar el vínculo declarado")
    def mark_rejected(self, request, queryset):
        self._close(request, queryset, Dispute.Status.REJECTED)
