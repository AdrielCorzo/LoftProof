"""Idioma: el del navegador mientras no elija; después, el que elija la persona."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import Resolver404, resolve, translate_url
from django.utils import translation
from django.utils.translation.trans_real import parse_accept_lang_header

from . import botblock, seo


class BrowserLanguageMiddleware:
    """El español vive en la raíz (/ranking/) y el inglés bajo /en/ (/en/ranking/).

    Mientras la persona no haya elegido idioma con el selector, manda la lengua principal de su navegador: español
    → español; inglés o cualquier otra lengua → inglés. Vale para todas las páginas, no solo la portada (quien llega
    a /ranking/ desde un enlace con el navegador en alemán ve /en/ranking/). Si ya eligió, se respeta su elección.
    Los buscadores y demás robots no se redirigen: ven siempre la dirección que piden."""

    BOT_WORDS = ("bot", "crawl", "spider", "preview", "facebookexternalhit")

    def __init__(self, get_response):
        self.get_response = get_response

    @classmethod
    def _wants_english(cls, request):
        cookie = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if cookie:
            return cookie == "en"
        agent = request.META.get("HTTP_USER_AGENT", "").lower()
        if any(word in agent for word in cls.BOT_WORDS):
            return False
        header = request.META.get("HTTP_ACCEPT_LANGUAGE", "")
        languages = parse_accept_lang_header(header) if header else ()
        if not languages or languages[0][0] == "*":
            return False  # el navegador no dice nada: español, el idioma por defecto
        return languages[0][0].split("-")[0] != "es"

    @staticmethod
    def _english_url(request):
        """La misma página bajo /en/, o None si la dirección no es una página con versión en inglés."""
        if translation.get_language_from_path(request.path_info):
            return None  # ya lleva prefijo de idioma (/en/…)
        with translation.override(settings.LANGUAGE_CODE):
            english = translate_url(request.get_full_path(), "en")
        return english if english.startswith("/en/") else None

    def __call__(self, request):
        if request.method in ("GET", "HEAD") and self._wants_english(request):
            english = self._english_url(request)
            if english:
                return redirect(english)
        return self.get_response(request)


def spoken_language(request):
    """«es» o «en» según lo que la persona eligió (cookie del selector) o la lengua principal de su navegador:
    español → español; inglés o cualquier otra → inglés. None si la petición no dice nada."""
    cookie = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
    if cookie in ("es", "en"):
        return cookie
    header = request.META.get("HTTP_ACCEPT_LANGUAGE", "")
    languages = parse_accept_lang_header(header) if header else ()
    if not languages or languages[0][0] == "*":
        return None
    return "es" if languages[0][0].split("-")[0] == "es" else "en"


class RememberLanguageMiddleware:
    """Guarda el idioma en la cuenta, para escribirle avisos y correos en su idioma.

    Solo cuenta lo que la persona usa de verdad: una página de la web (/… es español, /en/… es inglés) o la
    API, que no lleva idioma en la dirección y responde en el de la cookie o el navegador. El panel, los archivos
    (robots.txt, healthz) y los avisos de pago no cambian el idioma guardado."""

    def __init__(self, get_response):
        self.get_response = get_response

    @staticmethod
    def _page_language(request):
        prefix = translation.get_language_from_path(request.path_info)
        if prefix:
            return prefix
        try:
            return "es" if resolve(request.path_info).namespace == "web" else None
        except Resolver404:
            return None

    def __call__(self, request):
        user = getattr(request, "user", None)
        signed_in = user is not None and user.is_authenticated
        if request.path.startswith("/api/"):
            lang = spoken_language(request) or (user.language if signed_in else None)
            if lang in ("es", "en"):
                translation.activate(lang)
                request.LANGUAGE_CODE = lang
        else:
            lang = self._page_language(request)
        if signed_in and lang in ("es", "en") and user.language != lang:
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
        agent = request.META.get("HTTP_USER_AGENT", "")
        if request.path != "/robots.txt" and botblock.is_blocked_agent(agent):
            return HttpResponse("Forbidden", status=403, content_type="text/plain",
                                headers={"X-Robots-Tag": "noindex, nofollow"})
        if botblock.is_ai_search_agent(agent) and not botblock.ai_search_may_read(request):
            # Buscadores con IA: solo inicio, ranking y preguntas. Las fichas de paloma no salen de LoftProof.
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
