from django.contrib import admin, messages

from core.admin_mixins import LedgerAdminMixin
from races.models import Result

from .models import BreedingDeclaration, DeclaredYoungster, Pigeon
from .rings import normalize_ring
from .scoring import update_score


class ResultInline(admin.TabularInline):
    model = Result
    extra = 0
    autocomplete_fields = ("race",)
    fields = ("race", "rank")
    verbose_name_plural = "resultados de esta paloma"


@admin.register(Pigeon)
class PigeonAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("ring", "name", "owner_column", "year", "sex", "link_status", "score_column")
    list_filter = ("link_status", "sex", "country")
    search_fields = ("ring", "name", "owner_label")
    search_help_text = "Anilla (con o sin guiones), nombre de la paloma o palomar."
    list_select_related = ("owner",)
    autocomplete_fields = ("owner", "sire", "dam", "attested_by")
    readonly_fields = ("ring_raw", "score", "score_confidence", "score_updated_at", "created_at", "updated_at")
    inlines = (ResultInline,)
    actions = ("recalculate_scores", "mark_verified", "mark_disputed")
    fieldsets = (
        (None, {"fields": ("ring", "ring_raw", "name", "sex", "year", "country")}),
        ("Dueño", {"fields": ("owner", "owner_label")}),
        ("Padres", {"fields": ("sire", "dam", "link_status")}),
        ("Puntuación", {"fields": ("score", "score_confidence", "score_updated_at")}),
        ("Declaración de veracidad", {"classes": ("collapse",), "fields": ("attested_by", "attested_at", "attested_terms_version")}),
        ("Fechas", {"classes": ("collapse",), "fields": ("created_at", "updated_at")}),
    )

    def get_search_results(self, request, queryset, search_term):
        qs, may_have_duplicates = super().get_search_results(request, queryset, search_term)
        normalized = normalize_ring(search_term)
        if normalized.ok:
            qs = qs | queryset.filter(ring=normalized.ring)
        return qs, may_have_duplicates

    @admin.display(description="palomar", ordering="owner_label")
    def owner_column(self, obj):
        return obj.owner_display

    @admin.display(description="puntuación", ordering="score")
    def score_column(self, obj):
        return f"{obj.score:.1f}"

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        update_score(obj)

    @admin.action(description="Recalcular la puntuación")
    def recalculate_scores(self, request, queryset):
        count = 0
        for pigeon in queryset:
            update_score(pigeon)
            count += 1
        self.message_user(request, f"Puntuación recalculada en {count} palomas.", messages.SUCCESS)

    def _set_link(self, request, queryset, status):
        for pigeon in queryset:
            old = pigeon.get_link_status_display()
            pigeon.link_status = status
            pigeon.save(update_fields=["link_status"])
            update_score(pigeon)
            self._ledger(request, "admin.link_status", pigeon,
                         f"Admin cambió el vínculo de {pigeon.ring}: {old} → {pigeon.get_link_status_display()}")

    @admin.action(description="Marcar vínculo como verificado")
    def mark_verified(self, request, queryset):
        self._set_link(request, queryset, Pigeon.LinkStatus.VERIFIED)

    @admin.action(description="Marcar vínculo en disputa")
    def mark_disputed(self, request, queryset):
        self._set_link(request, queryset, Pigeon.LinkStatus.DISPUTED)


class DeclaredYoungsterInline(admin.TabularInline):
    model = DeclaredYoungster
    extra = 1


@admin.register(BreedingDeclaration)
class BreedingDeclarationAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("season", "sire", "dam", "breeder", "created_at")
    list_filter = ("season",)
    search_fields = ("sire__ring", "dam__ring", "breeder__email", "breeder__loft_name", "youngsters__ring")
    autocomplete_fields = ("breeder", "sire", "dam")
    list_select_related = ("sire", "dam", "breeder")
    inlines = (DeclaredYoungsterInline,)
