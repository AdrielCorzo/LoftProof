from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Aviso dentro de la web (la campana). Se guarda ya en el idioma del usuario."""

    class Kind(models.TextChoices):
        SERVICE = "service", "Servicio"
        MARKETING = "marketing", "Novedades"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications",
                             verbose_name="cuenta")
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices, default=Kind.SERVICE)
    title = models.CharField("título", max_length=160)
    body = models.TextField("texto", blank=True)
    url = models.CharField("enlace", max_length=300, blank=True)
    created_at = models.DateTimeField("fecha", auto_now_add=True)
    read_at = models.DateTimeField("leído", null=True, blank=True)

    class Meta:
        verbose_name = "aviso"
        verbose_name_plural = "avisos"
        ordering = ["-id"]
        indexes = [models.Index(fields=["user", "read_at"], name="notif_user_unread_idx")]

    def __str__(self):
        return self.title


class EmailJob(models.Model):
    """Cola de correos. La vacía `manage.py enviar_correos` (un temporizador cada minuto en el servidor)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="+", verbose_name="cuenta")
    to_email = models.EmailField("para")
    subject = models.CharField("asunto", max_length=200)
    text = models.TextField("texto")
    html = models.TextField("HTML", blank=True)
    unsubscribe_url = models.CharField("enlace de baja", max_length=400, blank=True)
    created_at = models.DateTimeField("creado", auto_now_add=True)
    sent_at = models.DateTimeField("enviado", null=True, blank=True, db_index=True)
    attempts = models.PositiveSmallIntegerField("intentos", default=0)
    error = models.CharField("error", max_length=300, blank=True)

    class Meta:
        verbose_name = "correo"
        verbose_name_plural = "cola de correos"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.to_email} · {self.subject}"


class Campaign(models.Model):
    class Kind(models.TextChoices):
        MARKETING = "marketing", "Novedades (solo a quien aceptó recibirlas)"
        SERVICE = "service", "Aviso de servicio (a todos: cambios importantes, incidencias)"

    class Audience(models.TextChoices):
        OWNERS = "owners", "Dueños de palomas (cuentas con al menos una paloma)"
        ALL = "all", "Todas las cuentas"

    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        SENT = "sent", "Enviada"

    name = models.CharField("nombre interno", max_length=120)
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices, default=Kind.MARKETING)
    audience = models.CharField("a quién", max_length=10, choices=Audience.choices, default=Audience.OWNERS)
    country = models.CharField("solo este país", max_length=2, blank=True, help_text="Código de 2 letras; vacío = todos.")
    subject_es = models.CharField("asunto (ES)", max_length=150)
    body_es = models.TextField("texto (ES)", help_text="Texto sencillo. Deja una línea en blanco entre párrafos.")
    subject_en = models.CharField("asunto (EN)", max_length=150)
    body_en = models.TextField("texto (EN)")
    link_url = models.CharField("enlace del botón", max_length=300, blank=True,
                                help_text="Opcional. Ruta dentro de la web (p. ej. /buscar/) o dirección completa.")
    send_email = models.BooleanField("enviar email", default=True)
    send_notification = models.BooleanField("enviar aviso en la web", default=True)
    status = models.CharField("estado", max_length=6, choices=Status.choices, default=Status.DRAFT)
    sent_at = models.DateTimeField("enviada", null=True, blank=True)
    recipients = models.PositiveIntegerField("destinatarios", default=0)
    emails_queued = models.PositiveIntegerField("emails en cola", default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", verbose_name="creada por")
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "campaña"
        verbose_name_plural = "campañas"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class AutoEmail(models.Model):
    """Interruptor de un correo automático a palomeros. Empieza apagado: mientras lo esté, no sale ninguno.
    Los textos están en notify/emails.py (español) y en django.po (inglés)."""

    class Key(models.TextChoices):
        DEADLINE = "deadline", "Recordatorio del cierre de declaraciones de parejas y pichones"

    key = models.CharField("correo", max_length=20, choices=Key.choices, unique=True)
    active = models.BooleanField("activo", default=False,
                                 help_text="Sin marcar, este correo no se envía a nadie.")
    updated_at = models.DateTimeField("modificado", auto_now=True)

    class Meta:
        verbose_name = "correo automático a palomeros"
        verbose_name_plural = "correos automáticos a palomeros"
        ordering = ["key"]

    def __str__(self):
        return self.get_key_display()

    @classmethod
    def is_active(cls, key):
        return cls.objects.filter(key=key, active=True).exists()

