"""Sitemap: las mismas páginas que se indexan (web/seo.py → INDEXABLE), cada una en español y en inglés con sus
enlaces hreflang. /sitemap.xml es el índice; hoy tiene una sola sección.

- paginas: inicio y ranking.

Las fichas de paloma no se indexan (noindex) y por eso no van en el sitemap.

Para añadir una página nueva que se indexe: su nombre en seo.INDEXABLE (y en seo.PAGES con su título) y en
StaticPagesSitemap.items()."""
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from . import seo


class _Bilingual(Sitemap):
    i18n = True
    languages = ["es", "en"]
    alternates = True
    x_default = True
    protocol = None  # el de la petición (https detrás de Nginx)


class StaticPagesSitemap(_Bilingual):
    def items(self):
        return ["home", "ranking"]

    def location(self, item):
        return reverse(f"web:{item}")

    def lastmod(self, item):
        return seo.last_update("pairs" if item == "ranking" else "pigeons")

    def changefreq(self, item):
        return "daily"

    def priority(self, item):
        return 1.0 if item == "home" else 0.9


SITEMAPS = {"paginas": StaticPagesSitemap}
