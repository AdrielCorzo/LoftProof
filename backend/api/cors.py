"""CORS de la API: solo para /api/ y solo para los orígenes de API_CORS_ORIGINS (config/security.py).

La aplicación web propia se sirve en un subdominio de loftproof.cloud (p. ej. https://app.loftproof.cloud).
Al ser el mismo sitio, la cookie de sesión (SameSite=Lax) viaja con las peticiones; nunca se relaja a
SameSite=None. Sin orígenes configurados no se añade ninguna cabecera: la API solo responde a su propio dominio.
"""
from django.conf import settings
from django.http import HttpResponse

ALLOWED_METHODS = "GET, POST, PATCH, DELETE, OPTIONS"
ALLOWED_HEADERS = "Content-Type, X-CSRFToken, Accept-Language"
PREFLIGHT_MAX_AGE = "600"


class ApiCorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith("/api/"):
            return self.get_response(request)
        origin = request.META.get("HTTP_ORIGIN", "")
        allowed = origin and origin in settings.API_CORS_ORIGINS
        if request.method == "OPTIONS" and request.META.get("HTTP_ACCESS_CONTROL_REQUEST_METHOD"):
            response = HttpResponse(status=204 if allowed else 403)
            if allowed:
                response["Access-Control-Allow-Methods"] = ALLOWED_METHODS
                response["Access-Control-Allow-Headers"] = ALLOWED_HEADERS
                response["Access-Control-Max-Age"] = PREFLIGHT_MAX_AGE
        else:
            response = self.get_response(request)
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Credentials"] = "true"
            response["Access-Control-Expose-Headers"] = "Content-Disposition, X-Verification-Code"
        vary = response.get("Vary")
        if "Origin" not in (vary or ""):
            response["Vary"] = f"{vary}, Origin" if vary else "Origin"
        return response
