from django.contrib import admin, messages

from core.admin_mixins import LedgerAdminMixin
from races.models import Result

from .lookup import alias_owner_ids
from .models import BreedingDeclaration, DeclaredYoungster, PairScore, Pigeon, Region, RingAlias, ScoringConfig
from .rings import ring_key
from .scoring import get_params, refresh_family, update_score


class RingAliasInline(admin.TabularInline):
    model = RingAlias
    extra = 0
    fields = ("raw", "key", "source", "created_at")
    readonly_fields = ("key", "created_at")
    verbose_name_plural = "otras formas de escribir su anilla (resultados y búsquedas la encuentran también así)"


class ResultInline(admin.TabularInline):
    model = Result
    extra = 0
    autocomplete_fields = ("race",)
    fields = ("race", "rank")
    verbose_name_plural = "resultados de esta paloma"


@admin.register(Pigeon)
class PigeonAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("ring", "name", "owner_column", "year", "sex", "link_status", "score_column")
    list_filter = ("link_status", "sex", "ranking_hidden", "country")
    search_fields = ("ring", "ring_raw", "name", "owner_label")
    search_help_text = "Anilla (con o sin guiones), nombre de la paloma o palomar."
    list_select_related = ("owner",)
    autocomplete_fields = ("owner", "sire", "dam", "attested_by")
    readonly_fields = ("ring_raw", "score", "score_confidence", "score_delta", "score_results", "score_relatives",
                       "score_sprint", "score_middle", "score_long", "score_updated_at", "created_at", "updated_at")
    inlines = (RingAliasInline, ResultInline)
    actions = ("recalculate_scores", "mark_verified", "mark_disputed")
    fieldsets = (
        (None, {"fields": ("ring", "ring_raw", "name", "sex", "year", "country")}),
        ("Dueño", {"fields": ("owner", "owner_label")}),
        ("Padres", {"fields": ("sire", "dam", "link_status")}),
        ("Puntuación", {"fields": ("score", "score_confidence", "score_delta", "score_results", "score_relatives",
                                   ("score_sprint", "score_middle", "score_long"), "score_updated_at"),
                        "description": "Se calcula sola. Los parámetros están en «Parámetros de la puntuación»."}),
        ("Ajuste manual y ranking", {"fields": ("manual_adjust", "manual_reason", "ranking_hidden"),
                                     "description": "Solo para corregir errores de datos. El ajuste se suma a la "
                                                    "puntuación calculada, se ve en la ficha pública y queda en el registro."}),
        ("Declaración de veracidad", {"classes": ("collapse",), "fields": ("attested_by", "attested_at", "attested_terms_version")}),
        ("Fechas", {"classes": ("collapse",), "fields": ("created_at", "updated_at")}),
    )

    def get_search_results(self, request, queryset, search_term):
        qs, may_have_duplicates = super().get_search_results(request, queryset, search_term)
        if search_term.strip():
            qs = qs | queryset.filter(ring=ring_key(search_term)) | queryset.filter(pk__in=alias_owner_ids(search_term))
        return qs, may_have_duplicates

    @admin.display(description="palomar", ordering="owner_label")
    def owner_column(self, obj):
        return obj.owner_display

    @admin.display(description="puntuación", ordering="score")
    def score_column(self, obj):
        mark = " ✎" if obj.manual_adjust else ""
        return f"{obj.score:.2f}{mark}"

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        limit = get_params().manual_limit
        base_clean = form.clean
        if "manual_adjust" in form.base_fields:
            form.base_fields["manual_adjust"].required = False  # vacío = sin ajuste

        def clean(self_form):
            data = base_clean(self_form)
            if data.get("manual_adjust") is None:
                data["manual_adjust"] = 0.0
            adjust = data.get("manual_adjust") or 0
            if abs(adjust) > limit:
                self_form.add_error("manual_adjust", f"Como máximo ±{limit:g} puntos (Parámetros de la puntuación).")
            return data

        form.clean = clean
        return form

    def save_related(self, request, form, formsets, change):
        # Después de guardar los resultados de la tabla de abajo (los que añade soporte a mano cuando falta uno):
        # así la puntuación de la paloma, de su familia y de sus parejas ya los incluye.
        super().save_related(request, form, formsets, change)
        refresh_family(form.instance)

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
            refresh_family(pigeon)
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


@admin.register(ScoringConfig)
class ScoringConfigAdmin(LedgerAdminMixin, admin.ModelAdmin):
    """Una sola ficha con todos los parámetros. Al guardar, las puntuaciones se recalculan solas por lotes."""

    readonly_fields = ("updated_at", "updated_by", "pending_now")
    fieldsets = (
        ("Parentesco: cuánto cuenta el resultado de cada pariente", {"fields": (
            "w_self", ("w_parent", "w_child", "w_sibling"), ("w_half_sibling", "w_grandparent", "w_grandchild"),
            ("w_uncle", "w_nephew", "w_cousin"))}),
        ("Tipo de carrera", {"fields": (("tier_final", "tier_national", "tier_hotspot", "tier_club"),)}),
        ("Tiempo, lote y verificación", {"fields": (
            "yearly_decay", ("field_size_adjust", "field_size_full", "field_size_cap"), "min_field_size",
            ("min_own_races", "min_children_raced"), "lost_performance",
            "verify_pending", "smoothing_k")}),
        ("Distancias (cortes de la AU)", {
            "description": "Velocidad: por debajo del medio fondo. Cada paloma tiene una puntuación general y otra "
                           "por distancia; las carreras sin distancia publicada solo cuentan en la general.",
            "fields": (("middle_from_miles", "long_from_miles"),)}),
        ("Ranking de parejas: tabla de parentesco", {
            "description": "Cuánto cuenta el resultado de cada pariente del macho o de la hembra. Si alguien es "
                           "pariente por los dos lados, cuenta una sola vez con el peso más alto.",
            "fields": ("pair_w_child", ("pair_w_half_child", "pair_w_sibling"), ("pair_w_parent", "pair_w_self"),
                       ("pair_w_grandchild", "pair_w_nephew", "pair_w_half_sibling"),
                       ("pair_w_grandparent", "pair_w_uncle", "pair_w_cousin"))}),
        ("Ranking de parejas: reglas", {"fields": (
            ("pair_result_k", "pair_smoothing_k"), ("pair_yearly_decay", "pair_max_years"), "pair_min_children",
            "ranking_home_size")}),
        ("Palomar completo y revisión de coherencia", {
            "description": "Las fechas de cierre de cada región están en «Regiones y temporadas».",
            "fields": ("complete_coverage", "max_young_per_pair")}),
        ("Ajustes manuales", {"fields": ("manual_adjust_limit",)}),
        ("Cambio", {"fields": ("change_note", "updated_at", "updated_by", "pending_now"),
                    "description": "Explica el motivo: queda en el registro encadenado. Las palomas se "
                                   "recalculan solas en las horas siguientes (cada hora, por lotes)."}),
    )

    def has_add_permission(self, request):
        return not ScoringConfig.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False

    list_display = ("__str__", "updated_at", "updated_by", "change_note")

    def change_view(self, request, object_id, form_url="", extra_context=None):
        ScoringConfig.objects.get_or_create(pk=1)
        return super().change_view(request, object_id, form_url, extra_context)

    def changelist_view(self, request, extra_context=None):
        ScoringConfig.objects.get_or_create(pk=1)  # siempre hay una ficha que editar
        return super().changelist_view(request, extra_context)

    @admin.display(description="palomas pendientes de recalcular")
    def pending_now(self, obj):
        from pigeons.management.commands.recalcular_puntuaciones import pending_queryset

        return f"{pending_queryset()[:100001].count():,}".replace(",", ".")

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
        PairScore.objects.update(stale=True)  # el ranking de parejas se recalcula en la próxima hora


@admin.register(Region)
class RegionAdmin(LedgerAdminMixin, admin.ModelAdmin):
    """Regiones del ranking y sus fechas. El cierre de declaraciones es el primer día de la temporada de pichones.

    «Fechas confirmadas» sin marcar = la fecha es una estimación y la web la enseña como provisional. La fuente
    o el motivo de cada fecha está en las notas internas."""

    list_display = ("name_es", "code", "continent", "active", "dates_verified", "young_column", "deadline_column",
                    "position")
    list_editable = ("active", "dates_verified", "position")
    list_filter = ("continent", "active", "dates_verified")
    search_fields = ("name_es", "name_en", "code", "countries")
    list_per_page = 100
    fieldsets = (
        (None, {"fields": (("name_es", "name_en"), ("code", "position"), ("continent", "countries"), "active",
                           "dates_verified")}),
        ("Cría", {"fields": (("breeding_start_day", "breeding_start_month", "breeding_start_offset"),
                             ("breeding_end_day", "breeding_end_month"))}),
        ("Temporada de pichones (su primer día es el cierre de declaraciones)", {
            "fields": (("young_start_day", "young_start_month", "young_start_offset"),
                       ("young_end_day", "young_end_month"))}),
        ("Temporada de adultas", {"fields": (("old_start_day", "old_start_month"), ("old_end_day", "old_end_month"))}),
        (None, {"fields": ("notes",)}),
    )

    @admin.display(description="pichones")
    def young_column(self, obj):
        return f"{obj.young_start_day}/{obj.young_start_month} – {obj.young_end_day}/{obj.young_end_month}"

    @admin.display(description="próximo cierre")
    def deadline_column(self, obj):
        from django.utils import timezone

        today = timezone.localdate()
        return obj.deadline(obj.open_season(today)).strftime("%d/%m/%Y")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and form.changed_data:
            PairScore.objects.filter(region=obj).update(stale=True)  # las fechas cambian qué pichones cuentan


@admin.register(PairScore)
class PairScoreAdmin(LedgerAdminMixin, admin.ModelAdmin):
    """Ranking de parejas: se calcula solo. Aquí solo se ajusta a mano o se saca del ranking."""

    list_display = ("pair_column", "region", "year", "age", "score_column", "score_returned", "children_competed",
                    "children_declared", "seasons", "complete", "ranking_hidden", "updated_at")
    list_filter = ("region", "age", "complete", "year", "ranking_hidden", "stale")
    search_fields = ("=sire__ring", "=dam__ring")
    search_help_text = "Anilla exacta del macho o de la hembra."
    list_select_related = ("sire", "dam", "region")
    raw_id_fields = ("sire", "dam")
    readonly_fields = ("sire", "dam", "region", "year", "age", "score", "score_delta", "confidence", "score_returned",
                       "confidence_returned", "competitors", "children", "children_competed", "children_returned",
                       "children_declared", "seasons", "complete", "results", "breakdown", "stale", "updated_at")
    fieldsets = (
        (None, {"fields": (("sire", "dam"), ("region", "year", "age"))}),
        ("Calculado", {"fields": (("score", "score_delta", "confidence"), ("score_returned", "confidence_returned"),
                                  ("children", "children_declared", "children_competed", "children_returned"),
                                  ("seasons", "complete"), ("competitors", "results"),
                                  "breakdown", ("stale", "updated_at"))}),
        ("Ajuste manual y ranking", {"fields": ("manual_adjust", "manual_reason", "ranking_hidden"),
                                     "description": "Solo para corregir errores de datos. Se muestra en la ficha "
                                                    "pública de la pareja y queda en el registro."}),
    )
    actions = ("recalculate",)

    def has_add_permission(self, request):
        return False

    @admin.display(description="pareja")
    def pair_column(self, obj):
        return f"{obj.sire.ring} × {obj.dam.ring}"

    @admin.display(description="puntuación", ordering="score")
    def score_column(self, obj):
        return f"{obj.score:.2f}" + (" ✎" if obj.manual_adjust else "")

    def get_search_results(self, request, queryset, search_term):
        return super().get_search_results(request, queryset, ring_key(search_term) if search_term.strip() else "")

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        limit = get_params().manual_limit
        base_clean = form.clean
        if "manual_adjust" in form.base_fields:
            form.base_fields["manual_adjust"].required = False

        def clean(self_form):
            data = base_clean(self_form)
            if data.get("manual_adjust") is None:
                data["manual_adjust"] = 0.0
            if abs(data["manual_adjust"]) > limit:
                self_form.add_error("manual_adjust", f"Como máximo ±{limit:g} puntos (Parámetros de la puntuación).")
            elif data["manual_adjust"] and not (data.get("manual_reason") or "").strip():
                self_form.add_error("manual_reason", "Escribe el motivo del ajuste manual.")
            return data

        form.clean = clean
        return form

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        from .pairs import save_pair

        save_pair(obj.sire_id, obj.dam_id)

    @admin.action(description="Recalcular estas parejas ahora")
    def recalculate(self, request, queryset):
        from .pairs import save_pair

        pairs = set(queryset.values_list("sire_id", "dam_id"))
        for sire_id, dam_id in pairs:
            save_pair(sire_id, dam_id)
        self.message_user(request, f"{len(pairs)} parejas recalculadas.", messages.SUCCESS)
