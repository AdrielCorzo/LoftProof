from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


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
    STRIKE_LIMIT = 3

    email = models.EmailField("email", unique=True)
    name = models.CharField("nombre", max_length=120)
    loft_name = models.CharField("palomar", max_length=120, blank=True, db_index=True)
    country = models.CharField("país", max_length=2, blank=True, help_text="Código de 2 letras, p. ej. US, BE, CU.")
    role = models.CharField("uso principal", max_length=20, choices=Role.choices, default=Role.BREEDER)
    status = models.CharField("estado", max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    strikes = models.PositiveSmallIntegerField("conflictos", default=0)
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

    def __str__(self):
        return f"{self.loft_name or self.name} <{self.email}>"

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        self.country = (self.country or "").strip().upper()
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.loft_name or self.name or self.email

    @property
    def can_upload(self):
        return self.is_active and self.status == self.Status.ACTIVE
