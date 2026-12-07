from django.contrib import admin, messages
from django.utils import timezone

from core.admin_mixins import LedgerAdminMixin

from pigeons.rings import normalize_ring

from .models import ImportJob, Race, Result, ResultSource


@admin.register(Race)
class RaceAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("name", "date", "country", "tier", "distance_km", "field_size", "permission", "source_status")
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


@admin.register(ResultSource)
class ResultSourceAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("name", "base_url", "permission", "enabled", "adapter", "robots_allowed", "robots_checked_at")
    list_filter = ("permission", "enabled", "adapter")
    search_fields = ("name", "base_url")
    readonly_fields = ("robots_allowed", "robots_checked_at", "created_at")
    actions = ("check_robots",)
    fieldsets = (
        (None, {"fields": ("name", "base_url", "enabled")}),
        ("Permiso", {"fields": ("permission", "permission_note", "robots_allowed", "robots_checked_at"),
                     "description": "Solo se importan fuentes activas cuyo permiso no sea «No lo permite» y cuyo "
                                    "robots.txt deje leer la página."}),
        ("Formato", {"fields": ("adapter", "config")}),
    )

    @admin.action(description="Revisar el robots.txt ahora")
    def check_robots(self, request, queryset):
        from .fetch import FetchError, robots_allows

        for source in queryset:
            try:
                source.robots_allowed = robots_allows(source.base_url, source.base_url)
            except FetchError as exc:
                self.message_user(request, f"{source}: {exc}", messages.WARNING)
                continue
            source.robots_checked_at = timezone.now()
            source.save(update_fields=["robots_allowed", "robots_checked_at"])
            self.message_user(request, f"{source}: {'permite' if source.robots_allowed else 'NO permite'} leer la web.")


@admin.register(ImportJob)
class ImportJobAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("race_name", "race_date", "source", "status", "summary", "created_at", "finished_at")
    list_filter = ("status", "source", "tier")
    search_fields = ("race_name", "url")
    autocomplete_fields = ("source",)
    readonly_fields = ("status", "stats", "error", "race", "created_by", "created_at", "started_at", "finished_at")
    actions = ("requeue",)
    fieldsets = (
        (None, {"fields": ("source", "url"),
                "description": "Se importa sola en unos minutos. Las palomas que no existan se crean sin dueño."}),
        ("Carrera", {"fields": ("race_name", "race_date", "tier", "country", "distance_km", "field_size", "organizer")}),
        ("Resultado", {"fields": ("status", "stats", "error", "race", "created_by", "created_at", "started_at",
                                  "finished_at")}),
    )

    @admin.display(description="resumen")
    def summary(self, obj):
        if obj.error:
            return obj.error[:80]
        s = obj.stats or {}
        if not s:
            return "—"
        bad = f" · {s['bad_rings']} anillas sin leer" if s.get("bad_rings") else ""
        return f"{s.get('results', 0)} resultados · {s.get('new_pigeons', 0)} nuevas{bad}"

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="Volver a poner en cola")
    def requeue(self, request, queryset):
        n = queryset.exclude(status=ImportJob.Status.RUNNING).update(status=ImportJob.Status.QUEUED, error="")
        self.message_user(request, f"{n} importaciones en cola.")
