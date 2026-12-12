"""Correo saliente. Sin EMAIL_HOST no se envía nada: los correos se escriben en el registro del servidor."""
from .env import env, env_bool, env_int

EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_CONFIGURED = bool(EMAIL_HOST)
EMAIL_BACKEND = ("django.core.mail.backends.smtp.EmailBackend" if EMAIL_CONFIGURED
                 else "django.core.mail.backends.console.EmailBackend")
EMAIL_PORT = env_int("EMAIL_PORT", 465)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", True)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_TIMEOUT = 20
CONTACT_EMAIL = env("CONTACT_EMAIL", "contact@loftproof.com")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", f"LoftProof <{CONTACT_EMAIL}>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
SITE_URL = env("SITE_URL", "https://loftproof.com").rstrip("/")
# Dirección postal al pie de los correos. En Estados Unidos la ley (CAN-SPAM) la exige en los correos comerciales,
# como los que se envían a los organizadores del directorio; vale un apartado de correos. Vacío = no se pone.
MAIL_POSTAL_ADDRESS = env("MAIL_POSTAL_ADDRESS", "").strip()
# Activar la cuenta por email solo tiene sentido si el correo sale de verdad.
EMAIL_VERIFICATION_REQUIRED = env_bool("EMAIL_VERIFICATION_REQUIRED", EMAIL_CONFIGURED)
