from django.contrib import admin

from core.admin_mixins import LedgerAdminMixin

from pigeons.rings import normalize_ring

from .models import Race, Result


@admin.register(Race)
class RaceAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("name", "date", "country", "tier", "field_size", "permission", "source_status")
    list_filter = ("tier", "permission", "source_status", "country")
    search_fields = ("name", "name_en", "organizer")
    date_hierarchy = "date"
    readonly_fields = ("created_at", "updated_at")


@admin.register(Result)
class ResultAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("race", "pigeon", "rank")
    search_fields = ("=pigeon__ring",)
    search_help_text = "Anilla exacta de la paloma (con o sin guiones)."
    autocomplete_fields = ("race", "pigeon")
    list_select_related = ("race", "pigeon")
    list_filter = ("race__tier",)

    def get_search_results(self, request, queryset, search_term):
        normalized = normalize_ring(search_term)
        term = normalized.ring if normalized.ok else search_term
        return super().get_search_results(request, queryset, term)
