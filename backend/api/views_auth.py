"""Cuenta: CSRF, sesión, registro, activación, contraseña y aceptación de políticas.

La sesión es la misma cookie de la web (HttpOnly, Secure, SameSite=Lax). Cada escritura lleva la cabecera
X-CSRFToken con el token de GET /auth/csrf/ (cambia al entrar: el de la respuesta de login sustituye al anterior).
"""
from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.utils.translation import gettext as _
from django.views.decorators.csrf import ensure_csrf_cookie

from accounts.models import User
from legal.services import accept, pending_for
from notify import emails
from notify.models import Notification
from notify.services import email_user
from web import throttle
from web.forms import LoginForm, ResetForm, SignupForm
from web.views import _client_meta, confirm_activation, create_account, send_activation

from .http import ApiError, as_bool, endpoint, invalid, ok, payload

LOGIN_WINDOW = 15 * 60


def me_data(request):
    user = request.user
    lang = request.LANGUAGE_CODE
    return {
        "loft_name": user.loft_name,
        "name": user.name,
        "email": user.email,  # solo la propia cuenta ve su email
        "country": user.country,
        "role": user.role,
        "language": user.language,
        "status": user.status,
        "email_verified": user.email_verified,
        "can_upload": user.can_upload,
        "credits": User.objects.filter(pk=user.pk).values_list("credits", flat=True).first() or 0,
        "referral_code": user.referral_code,
        "marketing_opt_in": user.marketing_opt_in,
        "unread_notifications": Notification.objects.filter(user=user, read_at__isnull=True).count(),
        "pending_policies": [{
            "kind": p.kind, "version": p.version,
            "title": p.title_en if lang == "en" else p.title_es,
            "effective_date": p.effective_date.isoformat(),
            "required_now": p.effective_date <= timezone.localdate(),
        } for p in pending_for(user)],
    }


@ensure_csrf_cookie
@endpoint(("GET",))
def csrf(request):
    return ok({"csrf_token": get_token(request)})


@endpoint(("GET",), login=True)
def me(request):
    return ok(me_data(request))


@endpoint(("POST",))
def login_view(request):
    data = payload(request)
    email = str(data.get("email") or "").strip().lower()[:254]
    ident = f"{email}|{throttle.client_ip(request)}"
    if throttle.is_blocked("login", ident, settings.LOGIN_ATTEMPTS_LIMIT):
        raise ApiError(429, "rate_limited", _("Demasiados intentos. Espera 15 minutos y vuelve a probar."))
    form = LoginForm(request, data={"username": email, "password": str(data.get("password") or "")})
    if not form.is_valid():
        throttle.hit("login", ident, LOGIN_WINDOW)
        raise ApiError(400, "invalid_login", _("Email o contraseña incorrectos."))
    throttle.reset("login", ident)
    login(request, form.get_user())
    return ok({**me_data(request), "csrf_token": get_token(request)})


@endpoint(("POST",))
def logout_view(request):
    logout(request)
    return ok({"csrf_token": get_token(request)})


@endpoint(("POST",))
def signup(request):
    if request.user.is_authenticated:
        raise ApiError(409, "already_authenticated", _("Ya tienes la sesión abierta."))
    if not settings.SIGNUP_OPEN and not settings.SIGNUP_INVITE_CODE:
        raise ApiError(403, "signup_closed", _("El registro está cerrado por ahora."))
    if throttle.is_blocked("signup", throttle.client_ip(request), settings.SIGNUPS_PER_IP_PER_HOUR):
        raise ApiError(429, "rate_limited", _("Demasiados registros desde esta conexión. Prueba más tarde."))
    data = payload(request)
    password = str(data.get("password") or "")
    form = SignupForm({
        "name": data.get("name", ""), "loft_name": data.get("loft_name", ""), "email": data.get("email", ""),
        "country": data.get("country", ""), "role": data.get("role") or User.Role.BREEDER,
        "password1": password, "password2": data.get("password2", password),
        "invite_code": data.get("referral_code") or data.get("invite_code") or "",
        "marketing": as_bool(data.get("marketing")),
        # Aceptar los términos y declarar que la información es real son obligatorios.
        "accept": as_bool(data.get("accept_terms")) and as_bool(data.get("attest")),
    })
    if not form.is_valid():
        raise invalid(form)
    _user, welcome = create_account(request, form)
    return ok({**me_data(request), "csrf_token": get_token(request),
               "welcome_credits": welcome.amount if welcome else 0,
               "activation_required": settings.EMAIL_VERIFICATION_REQUIRED}, status=201)


@endpoint(("POST",))
def activate(request):
    token = str(payload(request).get("token") or "")[:500]
    try:
        user, welcome = confirm_activation(token)
    except signing.BadSignature:
        user = welcome = None
    if user is None:
        raise ApiError(400, "bad_token", _("El enlace de activación no es válido o caducó. "
                                           "Entra en tu cuenta y pide uno nuevo."))
    return ok({"activated": True, "welcome_credits": welcome.amount if welcome else 0})


@endpoint(("POST",), login=True)
def resend_activation(request):
    if request.user.email_verified:
        return ok({"sent": False, "already_verified": True})
    ident = str(request.user.pk)
    if throttle.is_blocked("activation", ident, settings.ACTIVATION_EMAILS_PER_HOUR):
        raise ApiError(429, "rate_limited", _("Ya te enviamos varios correos. Revisa también la carpeta de spam y prueba más tarde."))
    throttle.hit("activation", ident, 3600)
    if not send_activation(request.user):
        raise ApiError(503, "email_unavailable", _("No pudimos enviar el email ahora. Prueba más tarde."))
    return ok({"sent": True})


@endpoint(("POST",))
def password_reset(request):
    """Siempre responde lo mismo, exista o no la cuenta: así no se puede averiguar qué emails están registrados."""
    ip = throttle.client_ip(request)
    if throttle.is_blocked("pwreset", ip, settings.PASSWORD_RESETS_PER_IP_PER_HOUR):
        raise ApiError(429, "rate_limited", _("Demasiadas solicitudes. Prueba más tarde."))
    throttle.hit("pwreset", ip, 3600)
    form = ResetForm({"email": str(payload(request).get("email") or "")[:254]})
    if form.is_valid():
        form.save(request=request, use_https=request.is_secure(), token_generator=default_token_generator)
    return ok({"sent": True})


@endpoint(("POST",))
def password_reset_confirm(request):
    data = payload(request)
    try:
        uid = force_str(urlsafe_base64_decode(str(data.get("uid") or "")))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is None or not default_token_generator.check_token(user, str(data.get("token") or "")):
        raise ApiError(400, "bad_token", _("El enlace para cambiar la contraseña no es válido o ya se usó. Pide uno nuevo."))
    password = str(data.get("new_password") or "")
    form = SetPasswordForm(user, {"new_password1": password, "new_password2": data.get("new_password2", password)})
    if not form.is_valid():
        raise invalid(form)
    form.save()
    email_user(user, emails.password_changed)
    return ok({"changed": True})


@endpoint(("GET",), login=True)
def policies_pending(request):
    return ok({"policies": me_data(request)["pending_policies"]})


@endpoint(("POST",), login=True)
def policies_accept(request):
    if not as_bool(payload(request).get("accept")):
        raise ApiError(400, "invalid", _("Marca la casilla para continuar."), {"accept": [_("Marca la casilla para continuar.")]})
    ip_addr, agent = _client_meta(request)
    accepted = []
    for policy in pending_for(request.user):
        accept(request.user, policy, ip=ip_addr, user_agent=agent)
        accepted.append({"kind": policy.kind, "version": policy.version})
    return ok({"accepted": accepted})
