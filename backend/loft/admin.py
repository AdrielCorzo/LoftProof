from django.contrib import admin, messages
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from core.admin_mixins import LargeTableAdminMixin, LedgerAdminMixin
from ledger.services import append

from .models import LoftBird, OwnershipClaim, Pair, PigeonNote, RecordUpload, Season, SeasonBird


class PairInline(admin.TabularInline):
    model = Pair
    extra = 0
    fields = ("number", "sire", "dam", "declaration")
    raw_id_fields = ("sire", "dam", "declaration")
    show_change_link = True


@admin.register(Season)
class SeasonAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    list_display = ("year", "user", "created_at")
    list_filter = ("year",)
    search_fields = ("user__email", "user__loft_name")
    raw_id_fields = ("user",)
    inlines = (PairInline,)


@admin.register(Pair)
class PairAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("season", "number", "sire", "dam", "declaration")
    search_fields = ("=sire__ring", "=dam__ring", "season__user__email")
    raw_id_fields = ("season", "sire", "dam", "declaration")
    list_select_related = ("season__user", "sire", "dam")


@admin.register(SeasonBird)
class SeasonBirdAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    list_display = ("season", "pigeon", "category", "pair")
    list_filter = ("category",)
    search_fields = ("=pigeon__ring", "season__user__email")
    raw_id_fields = ("season", "pigeon", "pair")
    list_select_related = ("season__user", "pigeon", "pair")


@admin.register(LoftBird)
class LoftBirdAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    list_display = ("pigeon", "user", "status", "status_at", "created_at")
    list_filter = ("status",)
    search_fields = ("=pigeon__ring", "user__email", "user__loft_name")
    raw_id_fields = ("user", "pigeon")
    list_select_related = ("user", "pigeon")


@admin.register(PigeonNote)
class PigeonNoteAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    """Notas privadas de los criadores: el equipo las ve solo para soporte."""
    list_display = ("pigeon", "user", "category", "happened_on", "created_at")
    list_filter = ("category",)
    search_fields = ("=pigeon__ring", "user__email")
    raw_id_fields = ("user", "pigeon")
    list_select_related = ("user", "pigeon")


@admin.register(RecordUpload)
class RecordUploadAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    list_display = ("created_at", "user", "season", "status", "problem", "checked_by", "ai_model",
                    "ai_input_tokens", "ai_output_tokens")
    list_filter = ("status", "problem", "checked_by", "ai_used")
    search_fields = ("user__email", "user__loft_name")
    raw_id_fields = ("user", "season")
    readonly_fields = ("public_id", "photo", "ai_used", "ai_model", "ai_input_tokens", "ai_output_tokens", "ai_error",
                       "data", "attested_at", "created_at", "problem", "checked_by")
    date_hierarchy = "created_at"


@admin.register(OwnershipClaim)
class OwnershipClaimAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("pigeon", "user", "results_label", "status", "created_at", "resolved_at")
    list_filter = ("status",)
    search_fields = ("=pigeon__ring", "user__email", "user__loft_name", "results_label")
    raw_id_fields = ("user", "pigeon", "resolved_by")
    readonly_fields = ("created_at", "resolved_at", "resolved_by")
    list_select_related = ("user", "pigeon")
    actions = ("approve", "reject")

    def _close(self, request, claim, status):
        claim.status = status
        claim.resolved_at = timezone.now()
        claim.resolved_by = request.user
        claim.save(update_fields=["status", "resolved_at", "resolved_by"])

    @admin.action(description="Aprobar: la cuenta pasa a figurar como dueño")
    def approve(self, request, queryset):
        from notify.services import notify

        done = skipped = 0
        for claim in queryset.filter(status=OwnershipClaim.Status.OPEN).select_related("pigeon", "user"):
            with transaction.atomic():
                pigeon = type(claim.pigeon).objects.select_for_update().get(pk=claim.pigeon_id)
                if pigeon.owner_id and pigeon.owner_id != claim.user_id:
                    skipped += 1
                    continue
                pigeon.owner = claim.user
                pigeon.owner_label = claim.user.display_name
                pigeon.save(update_fields=["owner", "owner_label"])
                self._close(request, claim, OwnershipClaim.Status.APPROVED)
                append(action="loft.claim_approved", actor=request.user, object_type=pigeon._meta.label,
                       object_id=str(pigeon.pk),
                       summary=f"Admin aprobó que {claim.user.display_name} figure como dueño de {pigeon.ring} "
                       f"(en los resultados: «{claim.results_label}»)")
            notify(claim.user, lambda c=claim: (_("Ya figuras como dueño de %(r)s") % {"r": c.pigeon.ring},
                                                 _("Revisamos tu pedido y la paloma ya aparece a tu nombre.")),
                   url=f"/paloma/{claim.pigeon.ring}/")
            done += 1
        self.message_user(request, f"{done} aprobados." + (f" {skipped} omitidos: la paloma ya tiene otro dueño." if skipped else ""),
                          messages.SUCCESS if not skipped else messages.WARNING)

    @admin.action(description="Rechazar el pedido")
    def reject(self, request, queryset):
        from notify.services import notify

        n = 0
        for claim in queryset.filter(status=OwnershipClaim.Status.OPEN).select_related("pigeon", "user"):
            self._close(request, claim, OwnershipClaim.Status.REJECTED)
            append(action="loft.claim_rejected", actor=request.user, object_type=claim._meta.label,
                   object_id=str(claim.pk), summary=f"Admin rechazó que {claim.user.display_name} figure como dueño de "
                   f"{claim.pigeon.ring}")
            notify(claim.user, lambda c=claim: (_("Pedido de dueño de %(r)s rechazado") % {"r": c.pigeon.ring},
                                                 _("No pudimos comprobar que la paloma sea tuya. Escríbenos si tienes pruebas.")),
                   url=f"/paloma/{claim.pigeon.ring}/")
            n += 1
        self.message_user(request, f"{n} rechazados.")
