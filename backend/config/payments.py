"""Créditos y pagos. Los precios se cambian aquí o con una variable del mismo nombre en el .env."""
from .env import env, env_int, env_list  # noqa: F401

CREDIT_PRICE_CENTS = env_int("CREDIT_PRICE_CENTS", 100)               # 1 crédito = 1 dólar
CREDITS_LOOKUP = env_int("CREDITS_LOOKUP", 1)                         # ver toda la información de una paloma
CREDITS_PEDIGREE = env_int("CREDITS_PEDIGREE", 3)                     # descargar su pedigrí en PDF
CREDITS_WELCOME = env_int("CREDITS_WELCOME", 5)                       # regalo al crear (activar) la cuenta
CREDITS_REFERRAL = env_int("CREDITS_REFERRAL", 3)                     # para quien invita, cuando el invitado activa su cuenta
LOOKUP_ACCESS_DAYS = env_int("LOOKUP_ACCESS_DAYS", 30)                # la paloma queda desbloqueada este tiempo
PEDIGREE_REDOWNLOAD_DAYS = env_int("PEDIGREE_REDOWNLOAD_DAYS", 7)     # volver a bajar el mismo pedigrí, gratis
CREDIT_PACKS = [int(n) for n in env_list("CREDIT_PACKS", "5,10,25,50")]
PEDIGREES_PER_USER_PER_HOUR = env_int("PEDIGREES_PER_USER_PER_HOUR", 30)
PEDIGREE_VERIFICATIONS_PER_IP_PER_HOUR = env_int("PEDIGREE_VERIFICATIONS_PER_IP_PER_HOUR", 60)
CREDIT_CHECKOUTS_PER_USER_PER_HOUR = env_int("CREDIT_CHECKOUTS_PER_USER_PER_HOUR", 20)
ADMIN_CREDIT_ADJUSTS_PER_HOUR = env_int("ADMIN_CREDIT_ADJUSTS_PER_HOUR", 30)  # ajustes a mano del administrador

# Stripe (pagos con tarjeta). Sin la clave, la compra queda desactivada y se avisa en la web.
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", "")
STRIPE_CONFIGURED = bool(STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET)
