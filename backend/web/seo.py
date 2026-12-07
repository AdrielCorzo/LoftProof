"""Qué páginas salen en buscadores y con qué título y descripción.

Solo se indexan el inicio, el ranking y la ficha de cada paloma (que sin cuenta muestra lo básico). Todo lo demás
(políticas, preguntas, registro, cuenta, subidas, parejas, buscador, errores) sale con noindex, tanto en la cabecera
X-Robots-Tag como en la etiqueta meta."""
from django.templatetags.static import static
from django.urls import translate_url
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

# nombre de la ruta (web/urls.py) → (título, descripción de unos 150 caracteres como máximo)
PAGES = {
    "home": (
        gettext_lazy("LoftProof · Pedigrí verificado de palomas mensajeras"),
        gettext_lazy("Sube el pedigrí de tu paloma mensajera: la IA lee las anillas y LoftProof lo verifica con otros "
                     "criadores. Ranking de parejas y tu palomar por años."),
    ),
    "ranking": (
        gettext_lazy("Ranking de parejas reproductoras de palomas · LoftProof"),
        gettext_lazy("Las mejores parejas reproductoras de palomas mensajeras, puntuadas por los resultados de toda "
                     "su familia en carreras y derbies one loft."),
    ),
}
INDEXABLE = {"home", "ranking", "pigeon"}
INDEX_ROBOTS = "index,follow,max-image-preview:large,noai,noimageai"


def _route(request):
    match = getattr(request, "resolver_match", None)
    if match is None or match.namespace != "web":
        return None, {}
    return match.url_name, match.kwargs


def is_indexable(request):
    """Página pública y estable, vista sin parámetros (los filtros y las páginas del ranking no se indexan)."""
    name, _kwargs = _route(request)
    if request.GET or request.method != "GET":
        return False
    return name in INDEXABLE


def robots_value(request):
    """Valor de la etiqueta meta robots. El ranking con filtros o páginas no se indexa, pero sí se sigue:
    así los buscadores llegan a las fichas de paloma que enlaza."""
    if is_indexable(request):
        return INDEX_ROBOTS
    name, _kwargs = _route(request)
    return "noindex,follow" if name == "ranking" and request.method == "GET" else "noindex"


def page_meta(request):
    """Título y descripción de la página, o (None, None) si la plantilla pone los suyos."""
    name, _kwargs = _route(request)
    return PAGES.get(name, (None, None))


def pigeon_meta(pigeon):
    """Título y descripción de la ficha de una paloma. Solo datos que ya ve cualquiera sin cuenta."""
    label = pigeon.ring_display + (f" {pigeon.name}" if pigeon.name else "")
    title = _("%(bird)s · Pedigrí de paloma mensajera · LoftProof") % {"bird": label}
    description = _("Pedigrí y puntuación familiar de la paloma %(bird)s: %(score)s sobre 100. Vínculos "
                    "verificados con otros criadores en LoftProof.") % {
        "bird": label, "score": round(pigeon.score)}
    return title, description


def alternates(request, languages):
    """Dirección de la página en cada idioma, para las etiquetas hreflang."""
    return [(code, request.build_absolute_uri(translate_url(request.path, code))) for code, _name in languages]


def absolute_static(request, path):
    return request.build_absolute_uri(static(path))
