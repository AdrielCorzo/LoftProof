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


class ForLoftProofFilter(admin.SimpleListFilter):
    """Casos que ya puede decidir el equipo: 3 meses sin acuerdo, o las dos partes dijeron que no hay acuerdo."""

    title = "quién decide"
    parameter_name = "decide"

    def lookups(self, request, model_admin):
        return (("lp", "Decide LoftProof (sin acuerdo o más de 3 meses)"), ("partes", "Aún entre las partes"))

    def queryset(self, request, queryset):
        from datetime import timedelta

        from django.conf import settings
        from django.db.models import Q
        from django.utils import timezone

        due = Q(escalated_at__isnull=False) | Q(created_at__lte=timezone.now() - timedelta(days=settings.DISPUTE_STAFF_AFTER_DAYS))
        if self.value() == "lp":
            return queryset.filter(due, status=Dispute.Status.OPEN)
        if self.value() == "partes":
            return queryset.filter(status=Dispute.Status.OPEN).exclude(due)
        return queryset


@admin.register(Dispute)
class DisputeAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("created_at", "pigeon", "position", "declared_ring", "kind", "status", "escalated", "case_link")
    list_filter = (ForLoftProofFilter, "status", "kind")
    search_fields = ("=pigeon__ring", "=declared_ring")
    list_select_related = ("pigeon",)
    autocomplete_fields = ("pigeon", "notify")
    readonly_fields = ("upload", "created_at", "issues", "notify_labels", "case_link")

    @admin.display(description="decide LoftProof", boolean=True)
    def escalated(self, obj):
        return obj.staff_can_decide

    @admin.display(description="caso")
    def case_link(self, obj):
        if not obj.pk:
            return "—"
        return format_html('<a href="/caso/{}/">Abrir el caso</a>', obj.pk)
