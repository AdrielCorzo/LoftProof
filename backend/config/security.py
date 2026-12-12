"""TODAS LAS REGLAS DE SEGURIDAD DE LOFTPROOF, EN UN SOLO SITIO.

Cada número se puede cambiar sin tocar código, con una variable del mismo nombre en
/etc/loftproof/loftproof.env. La explicación en lenguaje llano está en docs/SEGURIDAD.md.
El código que aplica cada regla se indica a la derecha.
"""
from .env import env, env_bool, env_int, env_list

# --- Acceso y cuentas -------------------------------------------------- web/views.py, web/throttle.py
LOGIN_ATTEMPTS_LIMIT = env_int("LOGIN_ATTEMPTS_LIMIT", 5)            # fallos por email+IP cada 15 min
SIGNUPS_PER_IP_PER_HOUR = env_int("SIGNUPS_PER_IP_PER_HOUR", 5)
PASSWORD_RESETS_PER_IP_PER_HOUR = env_int("PASSWORD_RESETS_PER_IP_PER_HOUR", 5)
PASSWORD_RESET_TIMEOUT = 60 * 60 * 2                                 # el enlace de contraseña caduca en 2 h
ACTIVATION_LINK_DAYS = env_int("ACTIVATION_LINK_DAYS", 3)            # el enlace de activación caduca en 3 días
ACTIVATION_EMAILS_PER_HOUR = env_int("ACTIVATION_EMAILS_PER_HOUR", 3)
PASSWORD_MIN_LENGTH = 10
ADMIN_SUPERUSER_ONLY = env_bool("ADMIN_SUPERUSER_ONLY", True)        # al panel solo entra el administrador

# Registro: abierto a todos, con código de invitación opcional. SIGNUP_OPEN=0 lo cierra: entonces solo
# entran quienes traen el código general (SIGNUP_INVITE_CODE) o el de un palomero con cuenta.
SIGNUP_OPEN = env_bool("SIGNUP_OPEN", True)
REFERRALS_PER_MONTH = env_int("REFERRALS_PER_MONTH", 20)             # invitaciones premiadas por palomero en 30 días
SIGNUP_INVITE_CODE = env("SIGNUP_INVITE_CODE", "")

# --- Subida de pedigríes e IA ------------------------------------------ core/security.py, pedigrees/
AI_READS_PER_USER_PER_DAY = env_int("AI_READS_PER_USER_PER_DAY", 10)  # frena el gasto de IA
PEDIGREE_MAX_UPLOAD_MB = env_int("PEDIGREE_MAX_UPLOAD_MB", 12)
PEDIGREE_IMAGE_MAX_SIDE = 1568                                        # la foto se reduce y pierde sus metadatos (GPS)
PIGEON_PHOTO_MAX_SIDE = env_int("PIGEON_PHOTO_MAX_SIDE", 900)         # foto de la paloma para el PDF: más pequeña, sin GPS
BAD_IMAGES_LIMIT = env_int("BAD_IMAGES_LIMIT", 3)                     # fotos que no son pedigríes, en 24 h
BAD_IMAGES_BLOCK_MINUTES = env_int("BAD_IMAGES_BLOCK_MINUTES", 60)    # …bloquean las subidas este tiempo
UPLOAD_BLOCKS_BEFORE_REVIEW = env_int("UPLOAD_BLOCKS_BEFORE_REVIEW", 3)  # con tantos bloqueos, la cuenta pasa a revisión
PEDIGREE_CONFLICTS_BEFORE_REVIEW = 3                                  # pedigríes en conflicto → cuenta a revisión

# --- Palomar por años: fotos de registros ------------------------------- loft/quality.py, loft/reader.py
# Antes de gastar IA se descartan las fotos que seguro no se leen. Comparten el límite diario de IA.
LOFT_PHOTO_MIN_SIDE = env_int("LOFT_PHOTO_MIN_SIDE", 700)             # px del lado mayor
LOFT_PHOTO_MIN_BRIGHTNESS = env_int("LOFT_PHOTO_MIN_BRIGHTNESS", 40)  # 0 = negro, 255 = blanco
LOFT_PHOTO_MIN_SHARPNESS = env_int("LOFT_PHOTO_MIN_SHARPNESS", 120)   # nitidez de la zona más nítida

# --- Importación de resultados (scraping) ------------------------------- races/fetch.py, races/ingest.py
SCRAPER_USER_AGENT = env("SCRAPER_USER_AGENT", "LoftProofBot/1.0 (+https://loftproof.com/politicas/sources/)")
SCRAPER_TIMEOUT_SECONDS = env_int("SCRAPER_TIMEOUT_SECONDS", 20)
SCRAPER_MAX_MB = env_int("SCRAPER_MAX_MB", 5)
SCRAPER_JOBS_PER_RUN = env_int("SCRAPER_JOBS_PER_RUN", 5)              # páginas por ejecución del temporizador
SCRAPER_DELAY_SECONDS = env_int("SCRAPER_DELAY_SECONDS", 3)            # pausa mínima entre dos visitas a la misma web
SCRAPER_MAX_DELAY_SECONDS = env_int("SCRAPER_MAX_DELAY_SECONDS", 60)   # si robots.txt pide más espera, no se lee esa web
SCRAPER_ROBOTS_CACHE_MINUTES = env_int("SCRAPER_ROBOTS_CACHE_MINUTES", 60)  # cada cuánto se vuelve a pedir robots.txt

# --- Directorio de one loft y clubes ------------------------------------- directory/outreach.py, web/views_directory.py
DIRECTORY_EMAILS_PER_RUN = env_int("DIRECTORY_EMAILS_PER_RUN", 40)     # correos a organizadores por día, como mucho
DIRECTORY_ACCESS_EMAILS_PER_HOUR = env_int("DIRECTORY_ACCESS_EMAILS_PER_HOUR", 3)  # enlaces de contraseña por ficha
DIRECTORY_PASSWORD_LINK_DAYS = env_int("DIRECTORY_PASSWORD_LINK_DAYS", 30)  # lo que vale el enlace del correo de bienvenida
DIRECTORY_RESULTS_MAX_MB = env_int("DIRECTORY_RESULTS_MAX_MB", 5)      # tamaño de un archivo de resultados
DIRECTORY_RESULTS_PER_DAY = env_int("DIRECTORY_RESULTS_PER_DAY", 30)   # archivos de resultados por ficha y día
DIRECTORY_RESULTS_INVITE_DAYS = env_int("DIRECTORY_RESULTS_INVITE_DAYS", 14)  # días tras la bienvenida
DIRECTORY_PEDIGREE_INVITE_DAYS = env_int("DIRECTORY_PEDIGREE_INVITE_DAYS", 45)  # días antes de la recepción o del cierre
DIRECTORY_ENTRIES_MAX_ROWS = env_int("DIRECTORY_ENTRIES_MAX_ROWS", 20000)  # filas de una lista de inscritos
DIRECTORY_ENTRIES_PER_DAY = env_int("DIRECTORY_ENTRIES_PER_DAY", 10)  # listas de inscritos por ficha y día

# --- Recordatorio del cierre de declaraciones a palomeros ---------------------------------- loft/reminders.py
DEADLINE_REMINDER_WEEKS = env_int("DEADLINE_REMINDER_WEEKS", 8)  # semanas antes del cierre en que empieza (0 = sin tope)
DEADLINE_REMINDERS_PER_RUN = env_int("DEADLINE_REMINDERS_PER_RUN", 1000)  # correos por día, como mucho

# --- Copias de seguridad ------------------------------------------------ deploy/backup.sh, core/admin_dashboard.py
BACKUP_STATUS_FILE = env("BACKUP_STATUS_FILE", "/var/lib/loftproof/backup-status.json")
BACKUP_MAX_AGE_HOURS = env_int("BACKUP_MAX_AGE_HOURS", 36)            # más tiempo sin copia → aviso en el panel

# --- Disputas ----------------------------------------------------------- pedigrees/cases.py
DISPUTE_STAFF_AFTER_DAYS = env_int("DISPUTE_STAFF_AFTER_DAYS", 90)    # LoftProof decide tras 3 meses sin acuerdo
CASE_MESSAGES_PER_HOUR = env_int("CASE_MESSAGES_PER_HOUR", 30)

# --- Límites de consulta (evitan que alguien se lleve la base de datos) --- web/views.py
SEARCHES_PER_USER_PER_HOUR = env_int("SEARCHES_PER_USER_PER_HOUR", 300)          # búsquedas y fichas abiertas
PIGEON_PAGES_PER_IP_PER_HOUR = env_int("PIGEON_PAGES_PER_IP_PER_HOUR", 300)      # fichas públicas sin cuenta
SEARCH_LOG_DAYS = env_int("SEARCH_LOG_DAYS", 365)   # las búsquedas guardadas de cada cuenta se borran pasado este tiempo

# --- Emparejar: consanguinidad de una pareja ---------------------------- pigeons/kinship.py, web/views_pairing.py
PAIRINGS_PER_USER_PER_HOUR = env_int("PAIRINGS_PER_USER_PER_HOUR", 120)          # parejas probadas y listas de candidatas
PAIRING_GENERATIONS = env_int("PAIRING_GENERATIONS", 9)                          # por encima de cada padre: 10 del pichón
PAIRING_MAX_ANCESTORS = env_int("PAIRING_MAX_ANCESTORS", 4000)                   # antepasados que se cargan como mucho
PAIRING_CANDIDATES = env_int("PAIRING_CANDIDATES", 60)                           # palomas del palomar que se comparan de una vez

# --- API para aplicaciones (/api/v1/) ---------------------------------- api/
# Orígenes que pueden llamar a la API desde el navegador, con la sesión (CORS con credenciales). Solo subdominios
# propios con HTTPS, p. ej. https://app.loftproof.com: la cookie de sesión es SameSite=Lax y no viaja a otros sitios.
# Vacío = la API solo la usa la propia web.
API_CORS_ORIGINS = env_list("API_CORS_ORIGINS", "")

# --- Navegador, cookies y HTTPS ---------------------------------------- Django, web/middleware.py
# Solo se cargan scripts, estilos e imágenes del propio sitio. Los estilos en línea (style="…") se permiten.
# form-action incluye Stripe: el botón «Pagar» redirige a su página de pago (Chrome lo bloquearía sin esto).
CONTENT_SECURITY_POLICY = env(
    "CONTENT_SECURITY_POLICY",
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'self' https://checkout.stripe.com; frame-ancestors 'none'",
)
PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
CSRF_FAILURE_VIEW = "web.views.csrf_failure"
HTTPS = env_bool("DJANGO_HTTPS", False)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 12
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 0)               # activar solo con dominio y certificado válidos
