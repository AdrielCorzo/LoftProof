from django.conf import settings
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from core.admin_mixins import LedgerAdminMixin

from django.http import FileResponse, Http404
from django.urls import path

from . import outreach, races, results, services
from .models import Audit, EntryList, Listing, ListingEvent, ListingRace, OutreachEmail, ResultsUpload


class EventInline(admin.TabularInline):
    model = ListingEvent
    extra = 0
    fields = ("position", "kind", "name", "date", "date_to", "when", "distance_km", "note")


class AuditInline(admin.StackedInline):
    model = Audit
    extra = 0
    fields = ("date", "result", ("site_ok", "place_ok", "contact_ok"), ("fees_ok", "calendar_ok"), "sources", "notes")
    ordering = ("-date", "-id")

    def has_change_permission(self, request, obj=None):
        return False  # una auditoría hecha no se reescribe: se añade otra


@admin.register(Listing)
class ListingAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("name", "kind", "country", "region", "city", "status", "partner", "needs_review", "reviewed_at",
                    "notified_at")
    list_filter = ("kind", "status", "partner", "needs_review", "email_opt_out",
                   ("contact_email", admin.EmptyFieldListFilter), "country")
    search_fields = ("name", "city", "contact_email", "website")
    prepopulated_fields = {"slug": ("name",)}
    raw_id_fields = ("account",)
    inlines = (EventInline, AuditInline)
    actions = ("publish_selected", "unpublish_selected", "send_listed", "find_races")
    readonly_fields = ("status", "reviewed_at", "public_link", "organizer_link", "invitation", "confirmed_at",
                       "notified_at", "results_invited_at", "pedigree_invited_at", "reminded_at", "removed_at",
                       "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("kind", "name", "slug", "season", "status", "reviewed_at", "public_link")}),
        ("Dónde está", {"fields": (("country", "region", "city"), ("address", "postal_code"))}),
        ("Contacto que se muestra", {"fields": ("website", "results_url", "rules_url", ("public_email", "public_phone"),
                                               ("manager", "affiliation"))}),
        ("Texto", {"fields": ("summary_es", "summary_en", "rules_es", "rules_en")}),
        ("One loft: costos y premios", {"fields": (
            ("capacity", "currency"), ("perch_fee", "activation_fee"), "fees_note_es", "fees_note_en",
            ("prize_total", "prize_basis"), "prize_note_es", "prize_note_en",
            ("intake_from", "intake_to", "replacements_until"), "clocking")}),
        ("Club", {"fields": (("members", "dues"), "combine")}),
        ("Partner y revisión", {"fields": (("partner", "partner_since"), "needs_review", "confirmed_at")}),
        ("Organizador (privado)", {"fields": (("contact_email", "language"), "account", "email_opt_out",
                                              "organizer_link", "invitation",
                                              ("notified_at", "results_invited_at", "pedigree_invited_at",
                                               "reminded_at"), "removed_at")}),
        ("Fechas", {"fields": (("created_at", "updated_at"),)}),
    )

    @admin.display(description="ficha pública")
    def public_link(self, obj):
        if not obj.pk or not obj.is_public:
            return "Se ve cuando esté publicada (acción «Publicar» de la lista, con una auditoría completa)."
        url = reverse("web:listing", args=[obj.kind, obj.slug])
        return format_html('<a href="{}" target="_blank" rel="noopener">{}</a>', url, url)

    @admin.display(description="si no tiene email: mensaje para WhatsApp, SMS o su formulario")
    def invitation(self, obj):
        if not obj.pk or obj.status != Listing.Status.PUBLISHED:
            return "Disponible cuando la ficha esté publicada."
        if obj.contact_email:
            return "Tiene email de contacto: recibe la bienvenida por correo."
        return format_html('<textarea readonly rows="7" cols="90">{}</textarea>', services.invitation_text(obj))

    @admin.display(description="enlace del organizador")
    def organizer_link(self, obj):
        if not obj.pk or obj.status == Listing.Status.REMOVED:
            return "—"
        return settings.SITE_URL + services.manage_path(obj)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for obj in formset.deleted_objects:
            obj.delete()
        for obj in instances:
            if isinstance(obj, Audit) and obj.auditor_id is None:
                obj.auditor = request.user
            obj.save()
        formset.save_m2m()

    @admin.action(description="Publicar (necesita una auditoría completa)")
    def publish_selected(self, request, queryset):
        for listing in queryset:
            try:
                services.publish(listing, by=request.user)
                self.message_user(request, f"«{listing.name}» publicada.", messages.SUCCESS)
            except services.DirectoryError as exc:
                self.message_user(request, f"«{listing.name}»: {exc}", messages.ERROR)

    @admin.action(description="Retirar del directorio (vuelve a auditoría)")
    def unpublish_selected(self, request, queryset):
        for listing in queryset:
            services.unpublish(listing, by=request.user)
        self.message_user(request, "Hecho.", messages.SUCCESS)

    @admin.action(description="Enviar el aviso de ficha publicada al organizador")
    def send_listed(self, request, queryset):
        for listing in queryset:
            reason = outreach.send(listing, OutreachEmail.Key.LISTED, by=request.user)
            if reason:
                self.message_user(request, f"«{listing.name}»: no se envió, {reason}.", messages.WARNING)
            else:
                self.message_user(request, f"«{listing.name}»: aviso en cola para {listing.contact_email}.",
                                  messages.SUCCESS)


    @admin.action(description="Buscar sus carreras (mismo organizador o página de resultados)")
    def find_races(self, request, queryset):
        total = sum(races.link_listing(listing, by=request.user) for listing in queryset)
        self.message_user(request, f"Carreras unidas: {total}. Las que no se encuentren solas se unen en "
                                   f"Directorio → Carreras de las fichas.", messages.SUCCESS)


@admin.register(ListingRace)
class ListingRaceAdmin(LedgerAdminMixin, admin.ModelAdmin):
    """Qué carreras corrieron en cada ficha. Se añaden a mano las que no se unen solas."""

    list_display = ("race", "listing", "source", "created_at")
    list_filter = ("source", "listing__kind")
    search_fields = ("listing__name", "race__name", "race__organizer")
    autocomplete_fields = ("race", "listing")
    readonly_fields = ("created_at",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.source = ListingRace.Source.MANUAL
        super().save_model(request, obj, form, change)


@admin.register(EntryList)
class EntryListAdmin(admin.ModelAdmin):
    """Listas de inscritos que suben los one loft. Solo lectura: se suben desde la ficha del organizador."""

    list_display = ("listing", "season", "rows", "owners_notified", "parents", "created_at")
    list_filter = ("season",)
    search_fields = ("listing__name",)
    readonly_fields = ("listing", "season", "uploaded_by", "original_name", "rows", "owners_notified", "parents",
                       "created_at")
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="con padre y madre")
    def parents(self, obj):
        from . import entries

        report = entries.report(obj)
        return f"{report['counts']['parents']} de {report['total']} ({report['percent']} %)"


@admin.register(Audit)
class AuditAdmin(admin.ModelAdmin):
    list_display = ("listing", "date", "result", "site_ok", "place_ok", "fees_ok", "calendar_ok", "contact_ok",
                    "auditor")
    list_filter = ("result", "date")
    search_fields = ("listing__name",)
    raw_id_fields = ("listing", "auditor")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(OutreachEmail)
class OutreachEmailAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("__str__", "active", "would_reach", "updated_at")
    actions = ("send_test",)
    readonly_fields = ("key", "would_reach", "legal_note", "updated_at")
    fieldsets = (
        (None, {"fields": ("key", "active", "would_reach", "legal_note")}),
        ("Español", {"fields": ("subject_es", "body_es", "button_es")}),
        ("English", {"fields": ("subject_en", "body_en", "button_en")}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="llegaría ahora a")
    def would_reach(self, obj):
        due = {OutreachEmail.Key.LISTED: outreach.pending_listed, OutreachEmail.Key.RESULTS: outreach.due_results,
               OutreachEmail.Key.PEDIGREES: outreach.due_pedigrees,
               OutreachEmail.Key.YEARLY: outreach.due_yearly}[obj.key]()
        total = len(due) if isinstance(due, list) else due.count()
        return f"{total} fichas (como mucho {settings.DIRECTORY_EMAILS_PER_RUN} correos al día)"

    @admin.display(description="antes de activarlo")
    def legal_note(self, obj):
        if settings.MAIL_POSTAL_ADDRESS:
            return f"Dirección postal al pie de los correos: {settings.MAIL_POSTAL_ADDRESS}"
        return ("Falta la dirección postal al pie (MAIL_POSTAL_ADDRESS en /etc/loftproof/loftproof.env). En Estados "
                "Unidos la ley CAN-SPAM la exige en los correos comerciales; vale un apartado de correos.")

    @admin.action(description="Enviarme una prueba a mi email")
    def send_test(self, request, queryset):
        for tpl in queryset:
            ok = outreach.send_test(tpl, request.user.email, request.user.language)
            self.message_user(request, f"Prueba de «{tpl}» {'enviada a' if ok else 'NO enviada a'} {request.user.email}.",
                              messages.SUCCESS if ok else messages.ERROR)


@admin.register(ResultsUpload)
class ResultsUploadAdmin(admin.ModelAdmin):
    """Resultados que suben los organizadores. No cuentan hasta que se importan desde aquí."""

    list_display = ("listing", "race_name", "race_date", "distance", "birds_sent", "rows", "status", "created_at")
    list_filter = ("status", "tier", "race_date")
    search_fields = ("listing__name", "race_name")
    actions = ("import_selected", "reject_selected")
    readonly_fields = ("listing", "uploaded_by", "race_name", "race_date", "tier", "distance_km", "release_point",
                       "birds_sent", "temperature_c", "conditions", "original_name", "file_link", "rows", "status", "race", "reviewed_by", "reviewed_at",
                       "created_at")
    fields = readonly_fields + ("note",)

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        return [path("<int:pk>/archivo/", self.admin_site.admin_view(self.download), name="directory_results_file"),
                *super().get_urls()]

    def download(self, request, pk):
        upload = ResultsUpload.objects.filter(pk=pk).first()
        if upload is None or not upload.file or not self.has_view_permission(request, upload):
            raise Http404
        return FileResponse(upload.file.open("rb"), as_attachment=True,
                            filename=f"resultados-{upload.pk}{upload.extension}")

    @admin.display(description="archivo")
    def file_link(self, obj):
        if not obj.pk or not obj.file:
            return "—"
        return format_html('<a href="{}">Descargar {}</a>', reverse("admin:directory_results_file", args=[obj.pk]),
                           obj.original_name)

    @admin.action(description="Importar a carreras (revisa antes el archivo)")
    def import_selected(self, request, queryset):
        for upload in queryset:
            try:
                race, stats = results.import_upload(upload, by=request.user)
                self.message_user(request, f"«{upload}»: {stats['results']} resultados importados, "
                                           f"{stats['new_pigeons']} palomas nuevas sin reclamar.", messages.SUCCESS)
            except services.DirectoryError as exc:
                self.message_user(request, f"«{upload}»: {exc}", messages.ERROR)

    @admin.action(description="Rechazar (escribe antes el motivo en el archivo)")
    def reject_selected(self, request, queryset):
        for upload in queryset:
            if not upload.note:
                self.message_user(request, f"«{upload}»: abre el archivo y escribe el motivo antes de rechazarlo.",
                                  messages.WARNING)
                continue
            try:
                results.reject_upload(upload, upload.note, by=request.user)
                self.message_user(request, f"«{upload}» rechazado; se avisó al organizador.", messages.SUCCESS)
            except services.DirectoryError as exc:
                self.message_user(request, f"«{upload}»: {exc}", messages.ERROR)
