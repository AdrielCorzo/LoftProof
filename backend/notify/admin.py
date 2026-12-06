from django.conf import settings
from django.contrib import admin, messages

from core.admin_mixins import LargeTableAdminMixin, LedgerAdminMixin

from .models import Campaign, EmailJob, Notification
from .services import _texts, campaign_recipients, send_campaign, send_now


@admin.register(Campaign)
class CampaignAdmin(LedgerAdminMixin, admin.ModelAdmin):
    list_display = ("name", "kind", "audience", "status", "sent_at", "recipients", "emails_queued")
    list_filter = ("status", "kind")
    search_fields = ("name", "subject_es")
    actions = ("send_test", "send_selected")
    readonly_fields = ("reach", "status", "sent_at", "recipients", "emails_queued", "created_by", "created_at")
    fieldsets = (
        (None, {"fields": ("name", "kind", "audience", "country", "reach")}),
        ("Español", {"fields": ("subject_es", "body_es")}),
        ("English", {"fields": ("subject_en", "body_en")}),
        ("Envío", {"fields": ("link_url", "send_email", "send_notification")}),
        ("Resultado", {"fields": ("status", "sent_at", "recipients", "emails_queued", "created_by", "created_at")}),
    )

    @admin.display(description="llegaría ahora a")
    def reach(self, obj):
        if not obj or not obj.pk:
            return "Guarda la campaña para ver a cuántas cuentas llegaría."
        note = "" if settings.EMAIL_CONFIGURED else " · El correo saliente aún no está configurado: los emails quedarán en cola."
        return f"{campaign_recipients(obj).count()} cuentas{note}"

    def has_change_permission(self, request, obj=None):
        if obj and obj.status == Campaign.Status.SENT:
            return False
        return super().has_change_permission(request, obj)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="Enviarme una prueba a mi email")
    def send_test(self, request, queryset):
        for campaign in queryset:
            subject, body = _texts(campaign, request.user.language)
            ok = send_now(request.user.email, "[PRUEBA] " + subject, body, campaign.link_url)
            level = messages.SUCCESS if ok else messages.ERROR
            self.message_user(request, f"Prueba de «{campaign.name}» {'enviada a' if ok else 'NO enviada a'} {request.user.email}.", level)

    @admin.action(description="Enviar ahora a los destinatarios")
    def send_selected(self, request, queryset):
        for campaign in queryset.filter(status=Campaign.Status.DRAFT):
            done = send_campaign(campaign, by=request.user)
            self.message_user(request, f"«{done.name}»: {done.recipients} cuentas, {done.emails_queued} emails en cola.",
                              messages.SUCCESS)


class ReadOnlyAdmin(LargeTableAdminMixin, admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(EmailJob)
class EmailJobAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "to_email", "subject", "sent_at", "attempts", "error")
    list_filter = (("sent_at", admin.EmptyFieldListFilter),)
    search_fields = ("=to_email",)


@admin.register(Notification)
class NotificationAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "user", "kind", "title", "read_at")
    list_filter = ("kind",)
    search_fields = ("=user__email",)
    list_select_related = ("user",)
