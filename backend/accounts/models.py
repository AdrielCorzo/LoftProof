from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.utils.translation import gettext

# Sin letras ni números que se confundan al dictarlos o copiarlos (O/0, I/1, L).
REFERRAL_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def normalize_phone(value: str) -> str:
    """«+1 (305) 555-0100» → «+13055550100». Solo cifras, con el + delante si lo traía."""
    value = (value or "").strip()
    digits = "".join(ch for ch in value if ch.isdigit())
    if not digits:
        return ""
    return ("+" if value.startswith("+") else "") + digits


def new_referral_code() -> str:
    while True:
        code = get_random_string(8, REFERRAL_ALPHABET)
        if not User.objects.filter(referral_code=code).exists():
            return code


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("El email es obligatorio.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", User.Role.ADMIN)
        extra.setdefault("email_verified", True)
        if not extra["is_staff"] or not extra["is_superuser"]:
            raise ValueError("Un superusuario necesita is_staff e is_superuser.")
        return self._create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        BREEDER = "breeder", "Criador"
        RACER = "racer", "Competidor"
        ORGANIZER = "organizer", "Organizador de derby"
        BUYER = "buyer", "Comprador"
        ADMIN = "admin", "Administrador"

    class Status(models.TextChoices):
        ACTIVE = "active", "Activa"
        REVIEW = "review", "En revisión"
        SUSPENDED = "suspended", "Suspendida"
        CLOSED = "closed", "Cerrada"

    # Cuentas con este número de pedigríes en conflicto pasan a revisión (Términos, apartado 9).
    STRIKE_LIMIT = settings.PEDIGREE_CONFLICTS_BEFORE_REVIEW

    email = models.EmailField("email", unique=True)
    name = models.CharField("nombre", max_length=120)
    loft_name = models.CharField("palomar", max_length=120, blank=True, db_index=True)
    country = models.CharField("país", max_length=2, blank=True, help_text="Código de 2 letras, p. ej. US, BE, CU.")
    phone = models.CharField("teléfono", max_length=20, blank=True,
                             help_text="Opcional, con el prefijo del país: +1 305 555 0100. Lo anota el administrador "
                                       "(p. ej. cuando alguien paga por Zelle); no se muestra a nadie más.")
    role = models.CharField("uso principal", max_length=20, choices=Role.choices, default=Role.BREEDER)
    status = models.CharField("estado", max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    strikes = models.PositiveSmallIntegerField("conflictos", default=0)
    email_verified = models.BooleanField("email confirmado", default=False)
    language = models.CharField("idioma", max_length=2, default="es")
    marketing_opt_in = models.BooleanField("acepta novedades por email", default=False)
    deadline_reminders = models.BooleanField(
        "recordatorios del cierre de declaraciones", default=True,
        help_text="Correo semanal hasta el cierre de declaraciones de su país (loft/reminders.py).")
    deadline_reminded_on = models.DateField("último recordatorio del cierre (fecha prevista)", null=True, blank=True,
                                            editable=False)
    upload_blocked_until = models.DateTimeField("subidas bloqueadas hasta", null=True, blank=True)
    upload_blocks = models.PositiveSmallIntegerField("bloqueos por fotos no válidas", default=0)
    referral_code = models.CharField("código de invitación", max_length=12, unique=True, null=True, blank=True,
                                     editable=False, help_text="Su código para invitar a otros palomeros.")
    referred_by = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="referrals",
                                    verbose_name="invitado por")
    credits = models.PositiveIntegerField("créditos", default=0,
                                          help_text="Solo cambia con un movimiento de créditos (acción del panel o compra).")
    is_staff = models.BooleanField("acceso al panel", default=False)
    is_active = models.BooleanField("activo", default=True)
    date_joined = models.DateTimeField("fecha de alta", default=timezone.now)

    objects = UserManager()

    EMAIL_FIELD = "email"
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        verbose_name = "cuenta"
        verbose_name_plural = "cuentas"
        ordering = ["-date_joined"]
        constraints = [models.CheckConstraint(condition=models.Q(credits__gte=0), name="user_credits_not_negative")]

    def __str__(self):
        return f"{self.loft_name or self.name} <{self.email}>"

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        self.country = (self.country or "").strip().upper()
        self.phone = normalize_phone(self.phone)[:20]
        if not self.referral_code:
            self.referral_code = new_referral_code()
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "referral_code"}
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        """Solo para el propio usuario y el panel de administración: puede ser el email."""
        return self.loft_name or self.name or self.email

    @property
    def public_name(self):
        """Lo único de la cuenta que ven otros usuarios y el público: el nombre del palomar. Nunca el nombre
        personal ni el email."""
        return self.loft_name.strip() or gettext("Palomar sin nombre")

    @property
    def can_upload(self):
        return self.is_active and self.status == self.Status.ACTIVE


class SecurityEvent(models.Model):
    """Lo que detectan las protecciones automáticas (fotos no válidas, bloqueos, cuentas a revisión)."""

    class Kind(models.TextChoices):
        BAD_IMAGE = "bad_image", "Foto que no es un pedigrí"
        UPLOAD_BLOCK = "upload_block", "Subidas bloqueadas temporalmente"
        REVIEW = "review", "Cuenta enviada a revisión"
        ADMIN_PASSWORD = "admin_password", "Contraseña incorrecta al ajustar créditos"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="security_events", verbose_name="cuenta")
    kind = models.CharField("tipo", max_length=14, choices=Kind.choices, db_index=True)
    detail = models.CharField("detalle", max_length=300, blank=True)
    created_at = models.DateTimeField("fecha", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "evento de seguridad"
        verbose_name_plural = "eventos de seguridad"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.user}"


class SearchLog(models.Model):
    """Cada búsqueda de palomas que hace una cuenta, para que el administrador pueda ver su actividad
    y detectar a quien intenta copiar la base de datos. Se borran solas pasado SEARCH_LOG_DAYS."""

    class Source(models.TextChoices):
        WEB = "web", "Web"
        API = "api", "App"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="search_logs", verbose_name="cuenta")
    query = models.CharField("texto buscado", max_length=200, blank=True)
    filters = models.CharField("filtros", max_length=300, blank=True)
    selected = models.CharField("ficha abierta", max_length=40, blank=True, help_text="Anilla de la paloma que abrió.")
    source = models.CharField("desde", max_length=3, choices=Source.choices, default=Source.WEB)
    created_at = models.DateTimeField("fecha", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "búsqueda"
        verbose_name_plural = "búsquedas de las cuentas"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "-created_at"], name="searchlog_user_date")]

    def __str__(self):
        return f"{self.query or self.selected or self.filters} · {self.user_id}"
