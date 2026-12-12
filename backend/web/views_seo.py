"""robots.txt, llms.txt y favicon. Los sitemaps están en web/sitemaps.py (config/urls.py los publica)."""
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
PRIVATE = ["/cuenta/", "/pedigri/", "/avisos/", "/caso/", "/pareja/", "/buscar/", "/pagos/", "/directorio/",
           "/paloma/*/pedigri", "/paloma/*/desbloquear", "/paloma/*/foto", "/paloma/*/nota", "/paloma/*/editar",
           "/paloma/*/en-mi-palomar"]
# Las rutas del inglés llevan /en/ delante. La API (/api/) es para la aplicación propia: nunca se rastrea.
PRIVATE_ALL = PRIVATE + ["/en" + path for path in PRIVATE] + ["/api/"]


@require_GET
@cache_control(max_age=3600)
def robots_txt(request):
    lines = [
        "# LoftProof: los buscadores pueden leer las páginas públicas. Los asistentes de IA que citan la fuente",
        "# con un enlace, solo el inicio, el ranking y las preguntas frecuentes. Los datos de LoftProof no se pueden",
        "# copiar, exportar ni usar para entrenar IA.",
        "",
    ]
    lines += [f"User-agent: {agent}" for agent in botblock.BLOCKED_AGENTS] + ["Disallow: /", ""]
    lines += [f"User-agent: {agent}" for agent in botblock.AI_SEARCH]
    lines += [f"Allow: {path}$" if path.endswith("/") else f"Allow: {path}" for path in botblock.ai_search_paths()
              if path != "/robots.txt"]
    lines += ["Disallow: /", ""]
    lines += ["User-agent: *"] + [f"Disallow: {path}" for path in PRIVATE_ALL]
    lines += ["", f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_GET
@cache_control(max_age=3600)
def llms_txt(request):
    """Resumen para asistentes de IA (formato llms.txt): qué es LoftProof, cifras reales del panel y qué pueden leer.

    Va en inglés, el idioma que esperan estos lectores, con el resumen también en español. Las cifras salen de los
    mismos parámetros que la puntuación, así que nunca se desfasan."""
    from pigeons.scoring import get_params

    params = get_params()
    km = settings.RACE_MIN_DISTANCE_KM
    facts = {
        "field": params.min_field, "children": params.pair_min_children, "decay": round((1 - params.pair_decay) * 100),
        "lookup": settings.CREDITS_LOOKUP, "pedigree": settings.CREDITS_PEDIGREE, "welcome": settings.CREDITS_WELCOME,
        "miles": round(km / 1.609344), "km": round(km), "email": settings.CONTACT_EMAIL,
    }

    def url(name, lang):
        with translation.override(lang):
            return request.build_absolute_uri(reverse(name))

    text = f"""# LoftProof

> LoftProof is a digital loft and pedigree verification platform for racing pigeon fanciers. Breeders keep their youngsters, breeding pairs and pedigrees organized by year; LoftProof checks every sire and dam against what other breeders declared and scores each breeding pair from 0 to 100 with the race results of its whole family in races of at least {facts["field"]} birds.

En español: LoftProof es un palomar digital para colombófilos. Guarda pichones, parejas y pedigríes por años, verifica cada padre y madre con lo que declararon otros criadores y puntúa cada pareja de 0 a 100 con los resultados de su familia en carreras de al menos {facts["field"]} palomas.

## Key facts

- Uploading and keeping your own pigeons, searching, the basic pigeon page and the ranking are free. Full information on another breeder's pigeon costs {facts["lookup"]} credit and a 4-generation pedigree PDF costs {facts["pedigree"]} credits (1 credit = 1 US dollar). New accounts get {facts["welcome"]} free credits.
- Race results are imported by LoftProof only from one loft races and club races whose websites allow it (robots.txt and terms of use). Only races over {facts["miles"]} miles ({facts["km"]} km) count; training tosses never do. Breeders do not upload results.
- Breeding pair ranking: pairs need at least {facts["children"]} youngsters declared before the flying season of their region, with results; each older season weighs {facts["decay"]}% less.
- Each parent link is "verified", "no evidence yet" or "disputed": verified links count fully, unproven ones count half and disputed ones do not count.
- Scores are estimates from the available data. They do not guarantee the ancestry, health or performance of any pigeon.
- Languages: Spanish at the root, English under /en/.

## Pages

- [LoftProof home (English)]({url("web:home", "en")}): what LoftProof does, top breeding pairs and youngsters, FAQ.
- [LoftProof inicio (español)]({url("web:home", "es")})
- [Breeding pair ranking]({url("web:ranking", "en")}): best racing pigeon breeding pairs by region, 0-100 score.
- [Ranking de parejas reproductoras]({url("web:ranking", "es")})
- [FAQ, including the full scoring formula]({url("web:faq", "en")})
- [Preguntas frecuentes]({url("web:faq", "es")})

## Usage

- AI answer engines that cite and link the source may read the pages listed above. Individual pigeon pages, pair pages and account areas are not available to AI agents.
- LoftProof data may not be copied, exported or used to train AI models (robots.txt and Terms of Use).
- Contact: {facts["email"]}
"""
    return HttpResponse(text, content_type="text/plain; charset=utf-8")


def favicon(request):
    return redirect(staticfiles_storage.url("img/favicon.ico"), permanent=True)
