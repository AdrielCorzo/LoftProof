"""Idioma: el del navegador la primera vez; después, el que elija la persona."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils.translation.trans_real import parse_accept_lang_header


class BrowserLanguageMiddleware:
    """Sin elección previa: español si el navegador lo pide; inglés para cualquier otro idioma.
    (Sin esto, un navegador en neerlandés o polaco vería la web en español.)"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        header = request.META.get("HTTP_ACCEPT_LANGUAGE")
        if header and settings.LANGUAGE_COOKIE_NAME not in request.COOKIES:
            choice = "en"
            for code, _q in parse_accept_lang_header(header):
                base = code.split("-")[0]
                if base in ("es", "en"):
                    choice = base
                    break
            request.META["HTTP_ACCEPT_LANGUAGE"] = choice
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
