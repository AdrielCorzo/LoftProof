"""Qué páginas salen en buscadores y con qué título y descripción.

Solo las páginas públicas y estables se indexan. Todo lo demás (cuenta, subidas, fichas de paloma, buscador,
errores) sale con noindex, tanto en la cabecera X-Robots-Tag como en la etiqueta meta."""
from django.conf import settings
from django.templatetags.static import static
from django.utils.translation import gettext_lazy as _

# nombre de la ruta (web/urls.py) → (título, descripción de unos 150 caracteres como máximo)
PAGES = {
    "home": (
        _("LoftProof · Pedigrí verificado de palomas mensajeras"),
        _("Sube el pedigrí de tu paloma mensajera: la IA lee las anillas y LoftProof lo verifica con otros criadores. "
          "Ranking de parejas y tu palomar por años."),
    ),
    "ranking": (
        _("Ranking de parejas reproductoras de palomas · LoftProof"),
        _("Las mejores parejas reproductoras de palomas mensajeras, puntuadas por los resultados de toda su familia "
          "en carreras y derbies one loft."),
    ),
    "faq": (
        _("Preguntas frecuentes: pedigrí y puntuación · LoftProof"),
        _("Cómo se verifica un pedigrí, cómo se calcula la puntuación familiar de 0 a 100, cómo funcionan los "
          "créditos y de dónde salen los resultados."),
    ),
    "signup": (
        _("Crear cuenta gratis · LoftProof"),
        _("Crea tu cuenta en LoftProof: guarda tus parejas y pichones por año, sube pedigríes con una foto y "
          "recibe créditos de regalo para probar."),
    ),
    "verify_form": (
        _("Comprobar un pedigrí de paloma · LoftProof"),
        _("Comprueba que el PDF de un pedigrí lo generó LoftProof y que no se alteró: escribe el código de "
          "verificación que aparece al pie."),
    ),
}
POLICIES = {
    "terms": _("Las reglas del servicio: qué es LoftProof, tu declaración de veracidad, usos prohibidos y cómo "
               "se resuelven los conflictos."),
    "privacy": _("Qué datos tratamos, para qué, con quién los compartimos y cómo ejercer tus derechos sobre ellos."),
    "sources": _("De dónde salen los resultados de carreras, cómo se verifica un vínculo y cómo se resuelven las "
                 "disputas entre criadores."),
}


def _route(request):
    match = getattr(request, "resolver_match", None)
    if match is None or match.namespace != "web":
        return None, {}
    return match.url_name, match.kwargs


def is_indexable(request):
    """Página pública y estable, vista sin parámetros (los filtros, páginas y códigos de invitación no se indexan)."""
    name, kwargs = _route(request)
    if request.GET or request.method != "GET":
        return False
    if name == "policy":
        return kwargs.get("kind") in POLICIES and not kwargs.get("version")
    if name == "signup":
        return settings.SIGNUP_OPEN
    if name == "verify_form":
        return True
    return name in PAGES


def page_meta(request):
    """Título y descripción de la página, o None si no está en la lista (usa los de su plantilla)."""
    name, kwargs = _route(request)
    if name == "policy" and kwargs.get("kind") in POLICIES:
        return None, POLICIES[kwargs["kind"]]
    return PAGES.get(name, (None, None))


def absolute_static(request, path):
    return request.build_absolute_uri(static(path))
