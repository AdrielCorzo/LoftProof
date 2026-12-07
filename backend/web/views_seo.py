from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import translation
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from . import botblock

# Zonas con cuenta o sin interés para un buscador: ni se rastrean. (Las políticas, las preguntas y el registro sí se
# rastrean, para que los buscadores lean su noindex.)
PRIVATE = ["/cuenta/", "/pedigri/", "/avisos/", "/caso/", "/pareja/", "/buscar/", "/pagos/",
           "/paloma/*/pedigri", "/paloma/*/desbloquear", "/paloma/*/foto", "/paloma/*/nota", "/paloma/*/editar",
           "/paloma/*/en-mi-palomar"]
# Las rutas del inglés llevan /en/ delante.
PRIVATE_ALL = PRIVATE + ["/en" + path for path in PRIVATE]


@require_GET
@cache_control(max_age=3600)
def robots_txt(request):
    lines = ["# Los datos de LoftProof no se pueden copiar, exportar ni usar para entrenar IA."]
    lines += [f"User-agent: {agent}" for agent in botblock.BLOCKED_AGENTS] + ["Disallow: /", ""]
    lines += ["User-agent: *"] + [f"Disallow: {path}" for path in PRIVATE_ALL]
    lines += ["", f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_GET
@cache_control(max_age=3600)
def sitemap_xml(request):
    """Solo el inicio y el ranking, cada uno en los dos idiomas con sus enlaces hreflang."""
    entries = []
    for name in ("home", "ranking"):
        urls = {}
        for code, _label in settings.LANGUAGES:
            with translation.override(code):
                urls[code] = request.build_absolute_uri(reverse(f"web:{name}"))
        alternates = "".join(f'<xhtml:link rel="alternate" hreflang="{code}" href="{url}"/>' for code, url in urls.items())
        alternates += f'<xhtml:link rel="alternate" hreflang="x-default" href="{urls[settings.LANGUAGE_CODE]}"/>'
        entries += [f"<url><loc>{url}</loc>{alternates}</url>" for url in urls.values()]
    xml = ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:xhtml="http://www.w3.org/1999/xhtml">' + "".join(entries) + "</urlset>")
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def favicon(request):
    return redirect(staticfiles_storage.url("img/favicon.ico"), permanent=True)
