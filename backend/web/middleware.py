"""Idioma: el del navegador la primera vez; después, el que elija la persona."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils.translation.trans_real import parse_accept_lang_header

from . import botblock, seo


class BrowserLanguageMiddleware:
    """El español vive en la raíz (/ranking/) y el inglés bajo /en/ (/en/ranking/).

    Solo la portada "/" manda a /en/ a quien no ha elegido idioma (o eligió inglés) y llega con el navegador en
    otro idioma que no sea español. Los buscadores y demás robots no se redirigen: ven siempre el español."""

    def __init__(self, get_response):
        self.get_response = get_response

    @staticmethod
    def _wants_english(request):
        cookie = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if cookie:
            return cookie == "en"
        agent = request.META.get("HTTP_USER_AGENT", "").lower()
        if any(word in agent for word in ("bot", "crawl", "spider", "preview", "facebookexternalhit")):
            return False
        header = request.META.get("HTTP_ACCEPT_LANGUAGE")
        if not header:
            return False
        for code, _q in parse_accept_lang_header(header):
            base = code.split("-")[0]
            if base in ("es", "en"):
                return base == "en"
        return True  # cualquier otro idioma: inglés

    def __call__(self, request):
        if request.path == "/" and request.method == "GET" and self._wants_english(request):
            return redirect("/en/")
        return self.get_response(request)


class RememberLanguageMiddleware:
    """Guarda el idioma en la cuenta, para escribirle avisos y correos en su idioma."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        lang = getattr(request, "LANGUAGE_CODE", "es")[:2]
        if user is not None and user.is_authenticated and lang in ("es", "en") and user.language != lang:
            get_user_model().objects.filter(pk=user.pk).update(language=lang)
            user.language = lang
        return self.get_response(request)


class SecurityHeadersMiddleware:
    """Cabeceras que le dicen al navegador qué puede cargar la página (config/security.py → CONTENT_SECURITY_POLICY).

    Solo se aceptan scripts, estilos e imágenes del propio sitio: si alguien consiguiera colar código en
    una página (por ejemplo en un nombre de paloma), el navegador no lo ejecutaría ni lo enviaría fuera."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path != "/robots.txt" and botblock.is_blocked_agent(request.META.get("HTTP_USER_AGENT", "")):
            return HttpResponse("Forbidden", status=403, content_type="text/plain",
                                headers={"X-Robots-Tag": "noindex, nofollow"})
        response = self.get_response(request)
        if settings.CONTENT_SECURITY_POLICY:
            response.headers.setdefault("Content-Security-Policy", settings.CONTENT_SECURITY_POLICY)
        response.headers.setdefault("Permissions-Policy", settings.PERMISSIONS_POLICY)
        if response.status_code != 200 or not seo.is_indexable(request):
            follow = response.status_code == 200 and seo.robots_value(request).endswith("follow")
            response.headers.setdefault("X-Robots-Tag", "noindex, follow" if follow else "noindex, nofollow")
        return response
