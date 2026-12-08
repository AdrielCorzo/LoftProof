"""Respuestas JSON de la API: formato de errores, lectura del cuerpo, permisos y paginación.

Errores: {"detail": texto para mostrar, "code": código estable, "fields": {campo: [textos]}}.
- 400 datos no válidos · 401 sin sesión · 402 sin créditos · 403 sin permiso, cuenta sin activar o políticas
  sin aceptar · 404 no existe · 405 método · 409 conflicto · 423 subidas bloqueadas · 429 límite por hora.
"""
from __future__ import annotations

import base64
import json
import re
from functools import wraps

from django.conf import settings
from django.http import Http404, JsonResponse
from django.utils import timezone
from django.utils.translation import gettext as _

from legal.services import pending_for


class ApiError(Exception):
    def __init__(self, status, code, detail, fields=None, extra=None):
        super().__init__(detail)
        self.status, self.code, self.detail, self.fields, self.extra = status, code, str(detail), fields, extra or {}

    def response(self):
        return error(self.status, self.code, self.detail, self.fields, **self.extra)


def ok(data=None, status=200):
    response = JsonResponse(data if data is not None else {"ok": True}, status=status,
                            json_dumps_params={"ensure_ascii": False})
    return response


def error(status, code, detail, fields=None, **extra):
    body = {"detail": str(detail), "code": code}
    if fields:
        body["fields"] = fields
    body.update(extra)
    return JsonResponse(body, status=status, json_dumps_params={"ensure_ascii": False})


def form_fields(form):
    """Errores de un formulario de Django como {campo: [textos]}; los generales van en «non_field»."""
    out = {}
    for field, errors in form.errors.items():
        out["non_field" if field == "__all__" else field] = [str(e) for e in errors]
    return out


def invalid(form):
    fields = form_fields(form)
    first = next(iter(fields.values()), [_("Revisa los datos.")])[0]
    return ApiError(400, "invalid", first, fields)


def payload(request) -> dict:
    """El cuerpo de la petición: JSON, o los campos de un formulario multipart (subida de fotos)."""
    content_type = (request.content_type or "").lower()
    if content_type == "application/json":
        if not request.body:
            return {}
        try:
            data = json.loads(request.body)
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "bad_json", _("El cuerpo de la petición no es JSON válido."))
        if not isinstance(data, dict):
            raise ApiError(400, "bad_json", _("El cuerpo de la petición tiene que ser un objeto JSON."))
        return data
    return request.POST.dict()


def as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "on", "yes", "si", "sí")


def endpoint(methods=("GET",), login=False):
    """Envuelve una vista de la API: método permitido, sesión obligatoria y errores en JSON.

    Las respuestas con datos de la cuenta no se guardan en cachés intermedias."""

    def decorate(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                response = error(405, "method_not_allowed", _("Método no permitido."))
                response["Allow"] = ", ".join(methods)
                return response
            if login and not request.user.is_authenticated:
                return error(401, "not_authenticated", _("Inicia sesión para continuar."))
            try:
                response = view(request, *args, **kwargs)
            except ApiError as exc:
                response = exc.response()
            except Http404:
                response = error(404, "not_found", _("No encontrado."))
            if request.user.is_authenticated:
                response["Cache-Control"] = "private, no-store"
            response.headers.setdefault("Vary", "Cookie, Accept-Language")
            return response

        wrapper.api_methods = methods
        return wrapper

    return decorate


# ---------------------------------------------------------------- requisitos de la cuenta
def require_active_email(user, action=None):
    if settings.EMAIL_VERIFICATION_REQUIRED and not user.email_verified:
        raise ApiError(403, "email_not_verified",
                       action or _("Activa tu cuenta con el enlace que te enviamos por email."))


def require_policies(user):
    """Antes de subir información o usar créditos, la cuenta tiene que aceptar las políticas vigentes."""
    due = [p for p in pending_for(user) if p.effective_date <= timezone.localdate()]
    if due:
        raise ApiError(403, "policies_pending", _("Acepta las políticas actualizadas para continuar."),
                       extra={"policies": [{"kind": p.kind, "version": p.version} for p in due]})


def require_ready(user, action=None):
    """Cuenta activada y políticas vigentes aceptadas: lo exigen subir información y usar créditos."""
    require_active_email(user, action)
    require_policies(user)


def require_can_write(user):
    """Cuenta en revisión o subidas en pausa por fotos no válidas: 423 con el motivo y los minutos que faltan."""
    from core import security
    from web.views import _blocked_reason

    reason = _blocked_reason(user)
    if reason:
        minutes = security.upload_block_minutes_left(user) if user.can_upload else None
        raise ApiError(423, "uploads_blocked" if user.can_upload else "account_review", reason,
                       extra={"retry_after_minutes": minutes} if minutes else None)


def throttled(request, scope, limit, crawlers_ok=False):
    from web.views import _throttled

    if _throttled(request, scope, limit, crawlers_ok=crawlers_ok):
        raise ApiError(429, "rate_limited", _("Demasiadas consultas seguidas. Prueba dentro de un rato."))


# ---------------------------------------------------------------- paginación
MAX_PAGES = 100  # nadie recorre la base de datos entera página a página
CURSOR = re.compile(r"^[A-Za-z0-9_-]{1,20}$")


def _encode(page: int) -> str:
    return base64.urlsafe_b64encode(f"p{page}".encode()).decode().rstrip("=")


def _decode(cursor: str) -> int:
    if not cursor:
        return 1
    try:
        text = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode() if CURSOR.match(cursor) else ""
    except (ValueError, UnicodeDecodeError):
        text = ""
    if not (text.startswith("p") and text[1:].isdigit()):
        raise ApiError(400, "bad_cursor", _("El cursor de la página no es válido."))
    return max(1, min(MAX_PAGES, int(text[1:])))


def page_number(request) -> int:
    return _decode((request.GET.get("cursor") or "").strip()[:20])


def paginate(request, queryset, serialize, size=20, extra=None):
    """Una página de resultados sin COUNT(*): se pide una fila de más para saber si hay siguiente.

    {"results": [...], "next": cursor | null, "previous": cursor | null}"""
    page = page_number(request)
    offset = (page - 1) * size
    rows = list(queryset[offset: offset + size + 1])
    has_next = len(rows) > size and page < MAX_PAGES
    body = {
        "results": [serialize(row) for row in rows[:size]],
        "next": _encode(page + 1) if has_next else None,
        "previous": _encode(page - 1) if page > 1 else None,
    }
    if extra:
        body.update(extra)
    return body
