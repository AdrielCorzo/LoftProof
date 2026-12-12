"""Qué páginas salen en buscadores, con qué título y descripción, y sus datos estructurados (JSON-LD).

Se indexan el inicio, el ranking, la ficha de cada paloma (que sin cuenta muestra lo básico) y el directorio de
one loft y clubes (sus listas por país, estado y ciudad, y cada ficha). Todo lo demás
(políticas, preguntas, registro, cuenta, subidas, parejas, buscador, errores) sale con noindex, tanto en la cabecera
X-Robots-Tag como en la etiqueta meta.

Estructura SEO-GEO (docs/seo/ESTRATEGIA_SEO_GEO.md): título «[búsqueda]: [lo que obtienen] (año)» de menos de 60
caracteres, descripción que responde primero, H1 con la búsqueda exacta, respuesta de 40-60 palabras bajo el H1,
H2 en forma de pregunta, preguntas frecuentes con schema FAQPage y bloque de confianza con fecha de actualización."""
import json

from django.core.cache import cache
from django.db.models import Max
from django.templatetags.static import static
from django.urls import translate_url
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

# nombre de la ruta (web/urls.py) → (título con %(year)s, descripción de 150 caracteres como máximo)
PAGES = {
    "home": (
        gettext_lazy("Pedigrí de palomas mensajeras: palomar digital gratis (%(year)s)"),
        gettext_lazy("LoftProof es un palomar digital para colombófilos: guarda pichones y parejas por años, "
                     "verifica el pedigrí con otros criadores y puntúa de 0 a 100."),
    ),
    "ranking": (
        gettext_lazy("Ranking de parejas reproductoras de palomas (%(year)s)"),
        gettext_lazy("Las mejores parejas reproductoras de palomas mensajeras, con puntuación de 0 a 100 según los "
                     "resultados de sus pichones en derbies one loft y carreras."),
    ),
}
# El directorio (one loft y clubes) solo publica información que el organizador ya tiene en su web: se indexa entero.
DIRECTORY = {"directory", "directory_country", "directory_region", "directory_city", "listing"}
INDEXABLE = {"home", "ranking", "pigeon"} | DIRECTORY
INDEX_ROBOTS = "index,follow,max-image-preview:large,max-snippet:-1"
# La ficha de paloma se indexa, pero sus datos no se ceden para entrenar IA (y los buscadores con IA no la leen:
# web/botblock.py).
PIGEON_ROBOTS = INDEX_ROBOTS + ",noai,noimageai"
LAST_UPDATE_SECONDS = 600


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
    name, _kwargs = _route(request)
    if is_indexable(request):
        return PIGEON_ROBOTS if name == "pigeon" else INDEX_ROBOTS
    return "noindex,follow" if name == "ranking" and request.method == "GET" else "noindex"


def page_meta(request):
    """Título y descripción de la página, o (None, None) si la plantilla pone los suyos."""
    name, _kwargs = _route(request)
    if name not in PAGES:
        return None, None
    title, description = PAGES[name]
    return str(title) % {"year": timezone.localdate().year}, str(description)


def pigeon_meta(pigeon):
    """Título y descripción de la ficha de una paloma. Solo datos que ya ve cualquiera sin cuenta."""
    label = pigeon.ring_display + (f" {pigeon.name}" if pigeon.name else "")
    title = _("%(bird)s · Pedigrí de paloma mensajera · LoftProof") % {"bird": label}
    description = _("Pedigrí de la paloma %(bird)s. Vínculos verificados con otros criadores en "
                    "LoftProof.") % {"bird": label}
    return title, description


def alternates(request, languages):
    """Dirección de la página en cada idioma, para las etiquetas hreflang."""
    return [(code, request.build_absolute_uri(translate_url(request.path, code))) for code, _name in languages]


def absolute_static(request, path):
    return request.build_absolute_uri(static(path))


# ---------------------------------------------------------------- fecha de actualización (bloque de confianza)
def last_update(kind):
    """Último cálculo de puntuaciones: «pigeons» (fichas y portada) o «pairs» (ranking). None si aún no hay."""
    key = f"loftproof:seo-updated:{kind}"
    value = cache.get(key)
    if value is None:
        from pigeons.models import PairScore, Pigeon

        if kind == "pairs":
            value = PairScore.objects.aggregate(d=Max("updated_at"))["d"]
        else:
            value = Pigeon.objects.aggregate(d=Max("score_updated_at"))["d"]
        cache.set(key, value or "", LAST_UPDATE_SECONDS)
    return value or None


def modified_date(kind):
    """Fecha para el bloque de confianza y dateModified: el último cálculo, o hoy si todavía no hay datos."""
    value = last_update(kind)
    return timezone.localdate(value) if value else timezone.localdate()


# ---------------------------------------------------------------- datos estructurados (JSON-LD)
def dump(data):
    """JSON seguro dentro de <script>: ningún texto puede cerrar la etiqueta."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace(
        "&", "\\u0026")


def site_url(request):
    return request.build_absolute_uri("/")


def organization(request):
    from django.conf import settings

    site = site_url(request)
    return {"@type": "Organization", "@id": site + "#org", "name": "LoftProof", "url": site,
            "logo": absolute_static(request, "img/logo-512.png"), "email": settings.CONTACT_EMAIL,
            "slogan": "Prove your pedigree"}


def website(request, description):
    site = site_url(request)
    return {"@type": "WebSite", "@id": site + "#web", "url": site, "name": "LoftProof",
            "description": str(description), "inLanguage": ["es", "en"], "publisher": {"@id": site + "#org"}}


def webpage(request, name, description, modified, breadcrumb=None):
    site = site_url(request)
    url = request.build_absolute_uri(request.path)
    data = {"@type": "WebPage", "@id": url + "#page", "url": url, "name": str(name),
            "description": str(description), "inLanguage": request.LANGUAGE_CODE, "isPartOf": {"@id": site + "#web"},
            "publisher": {"@id": site + "#org"}, "author": {"@id": site + "#org"}, "dateModified": modified.isoformat()}
    if breadcrumb:
        data["breadcrumb"] = {"@id": url + "#breadcrumb"}
    return data


def breadcrumb_list(request, items):
    """items: [(nombre, dirección absoluta), …] del inicio a la página actual."""
    url = request.build_absolute_uri(request.path)
    return {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": str(name), "item": link}
        for i, (name, link) in enumerate(items, start=1)]}


def faq_page(items):
    """FAQPage con las mismas preguntas y respuestas que se ven en la página."""
    from django.utils.html import strip_tags

    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": str(q),
         "acceptedAnswer": {"@type": "Answer", "text": " ".join(strip_tags(str(a).replace("<", " <")).split())}}
        for _n, q, a in items]}


def graph(*nodes):
    return dump({"@context": "https://schema.org", "@graph": [node for node in nodes if node]})
