"""Configuración de LoftProof.

Todo lo sensible o que cambia entre entornos se lee de variables de entorno.
En el servidor vienen de /etc/loftproof/loftproof.env (fuera del repositorio).
"""
import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent


def env(key, default=None):
    value = os.environ.get(key)
    return default if value is None or value.strip() == "" else value.strip()


def env_bool(key, default=False):
    return env(key, "1" if default else "0").lower() in ("1", "true", "yes", "on")


def env_list(key, default=""):
    return [item.strip() for item in env(key, default).split(",") if item.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "solo-para-desarrollo-local-no-usar-en-produccion"
    else:
        raise ImproperlyConfigured("Falta DJANGO_SECRET_KEY.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "core.admin_config.LoftProofAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "core",
    "accounts",
    "ledger",
    "pigeons",
    "races",
    "legal",
    "pedigrees",
    "web",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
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
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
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

# Registro: cerrado por defecto. Con SIGNUP_INVITE_CODE solo entra quien tenga el código;
# con SIGNUP_OPEN=1 cualquiera. Abrirlo al público solo después de la revisión legal.
SIGNUP_OPEN = env_bool("SIGNUP_OPEN", False)
SIGNUP_INVITE_CODE = env("SIGNUP_INVITE_CODE", "")
CONTACT_EMAIL = env("CONTACT_EMAIL", "contact@loftproof.cloud")

# Límites para frenar abusos y gasto de IA.
LOGIN_ATTEMPTS_LIMIT = int(env("LOGIN_ATTEMPTS_LIMIT", "5"))  # por email+IP cada 15 minutos
SIGNUPS_PER_IP_PER_HOUR = int(env("SIGNUPS_PER_IP_PER_HOUR", "5"))
AI_READS_PER_USER_PER_DAY = int(env("AI_READS_PER_USER_PER_DAY", "10"))
PEDIGREE_MAX_UPLOAD_MB = int(env("PEDIGREE_MAX_UPLOAD_MB", "12"))
PEDIGREE_IMAGE_MAX_SIDE = 1568  # tamaño que recomienda Anthropic: más grande solo gasta más tokens

# Ruta del panel: en producción es una ruta difícil de adivinar (la genera el despliegue).
ADMIN_URL = env("DJANGO_ADMIN_URL", "admin/").strip("/") + "/"

# HTTPS detrás de Nginx.
HTTPS = env_bool("DJANGO_HTTPS", False)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 12
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
# HSTS solo con un certificado válido de un dominio (nunca con el autofirmado de la IP).
SECURE_HSTS_SECONDS = int(env("DJANGO_HSTS_SECONDS", "0"))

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

# Textos legales versionados en el repositorio (docs/legal).
LEGAL_DOCS_DIR = Path(env("LEGAL_DOCS_DIR", str(REPO_DIR / "docs" / "legal")))
