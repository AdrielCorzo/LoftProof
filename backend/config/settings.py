"""Configuración de LoftProof.

Todo lo sensible o que cambia entre entornos se lee de variables de entorno.
En el servidor vienen de /etc/loftproof/loftproof.env (fuera del repositorio).
"""
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from .email import *  # noqa: F401,F403 — correo saliente
from .payments import *  # noqa: F401,F403 — créditos y pagos
from .env import env, env_bool, env_list
from .security import *  # noqa: F401,F403 — todas las reglas de seguridad

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent


DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "solo-para-desarrollo-local-no-usar-en-produccion"
    else:
        raise ImproperlyConfigured("Falta DJANGO_SECRET_KEY.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")
# La aplicación de /api/ (otro subdominio) envía formularios con su propio origen: también tiene que ser de confianza.
CSRF_TRUSTED_ORIGINS += [o for o in API_CORS_ORIGINS if o not in CSRF_TRUSTED_ORIGINS]  # noqa: F405

INSTALLED_APPS = [
    "core.admin_config.LoftProofAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "django.contrib.sitemaps",
    "core",
    "accounts",
    "ledger",
    "pigeons",
    "races",
    "legal",
    "pedigrees",
    "loft",
    "credits",
    "notify",
    "directory",
    "web",
    "api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "api.cors.ApiCorsMiddleware",
    "web.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "web.middleware.BrowserLanguageMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "web.middleware.RememberLanguageMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "web.context_processors.site",
            ],
        },
    },
]

DATABASES = {
    "default": dj_database_url.config(
        env="DATABASE_URL",
        default="postgres://loftproof:loftproof@127.0.0.1:5432/loftproof",
        conn_max_age=60,
        conn_health_checks=True,
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": PASSWORD_MIN_LENGTH}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es"
LANGUAGES = [("es", "Español"), ("en", "English")]
LOCALE_PATHS = [BASE_DIR / "locale"]
LANGUAGE_COOKIE_NAME = "lp_lang"
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365
TIME_ZONE = "America/New_York"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# En producción cada archivo estático lleva una huella en el nombre: al cambiar el CSS,
# el navegador descarga el nuevo en vez de usar una copia vieja guardada.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
                    else "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"},
}
STATIC_ROOT = Path(env("DJANGO_STATIC_ROOT", str(BASE_DIR / "staticfiles")))
MEDIA_ROOT = Path(env("DJANGO_MEDIA_ROOT", str(BASE_DIR / "media")))
MEDIA_URL = "/media/"  # Las fotos de pedigrí son privadas: nunca las sirve Nginx directamente.

# Caché (Redis en el servidor; memoria local en desarrollo y pruebas).
REDIS_URL = env("REDIS_URL", "")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL,
                          "KEY_PREFIX": "loftproof"}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

LOGIN_URL = "web:login"
LOGIN_REDIRECT_URL = "web:dashboard"
LOGOUT_REDIRECT_URL = "web:home"

# Ruta del panel: en producción es una ruta difícil de adivinar (la genera el despliegue).
ADMIN_URL = env("DJANGO_ADMIN_URL", "admin/").strip("/") + "/"

# Carreras que se importan de los derbies: solo las de más de esta distancia (100 millas = 160,9 km).
RACE_MIN_DISTANCE_KM = float(env("RACE_MIN_DISTANCE_KM", "160.9"))
# Los resultados de una carrera se vuelven a leer y se actualizan hasta N días después; luego quedan cerrados.
RESULTS_UPDATE_DAYS = int(env("RESULTS_UPDATE_DAYS", "5"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", "INFO")},
}

# Inteligencia artificial: Haiku por defecto (barato); Sonnet solo como respaldo.
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY", "")
AI_MODEL_FAST = env("AI_MODEL_FAST", "claude-haiku-5-5")
AI_MODEL_STRONG = env("AI_MODEL_STRONG", "claude-sonnet-5-5")
# Lectura de fotos con IA en segundo plano (servicio loftproof-reader). En desarrollo, en el momento.
AI_BACKGROUND = env_bool("AI_BACKGROUND", not DEBUG)
AI_QUEUE_SLOW_SECONDS = 180  # pasado este tiempo en cola, la pantalla de espera ofrece seguir a mano

# Textos legales versionados en el repositorio (docs/legal).
LEGAL_DOCS_DIR = Path(env("LEGAL_DOCS_DIR", str(REPO_DIR / "docs" / "legal")))

# Avisos de errores por email: ERROR_ALERT_EMAILS=tu@ejemplo.com (separados por comas) en el .env.
# El aviso nunca incluye lo que la persona escribió en formularios (contraseñas, notas…).
ADMINS = [("LoftProof", email) for email in env_list("ERROR_ALERT_EMAILS", "")]
DEFAULT_EXCEPTION_REPORTER_FILTER = "core.errors.PrivateExceptionReporterFilter"
if ADMINS and EMAIL_CONFIGURED:  # noqa: F405 — viene de config/email.py
    LOGGING["handlers"]["mail_admins"] = {"class": "django.utils.log.AdminEmailHandler", "level": "ERROR",
                                          "include_html": False}
    LOGGING["loggers"] = {"django.request": {"handlers": ["console", "mail_admins"], "level": "ERROR",
                                             "propagate": False}}
