"""Sitemaps: las mismas páginas que se indexan (web/seo.py → INDEXABLE), cada una en español y en inglés con sus
enlaces hreflang. /sitemap.xml es el índice; cada sección se reparte en páginas (?p=2…) de 10.000 direcciones.

- paginas: inicio y ranking.
- palomas: las fichas con contenido propio. Una ficha sin resultados de la paloma ni de su familia sería una página
  vacía para Google (contenido escaso): no se lista hasta que tenga resultados. Las que el equipo sacó del ranking
  tampoco. Las fichas nuevas entran solas en cuanto cumplen la condición.
- directorio: las listas de one loft y clubes de cada lugar con fichas publicadas, y cada ficha.

Para añadir una página nueva que se indexe: su nombre en seo.INDEXABLE (y en seo.PAGES con su título) y en
StaticPagesSitemap.items()."""
from django.contrib.sitemaps import Sitemap
from django.db.models import Max
from django.db.models.functions import Greatest
from django.urls import reverse

from pigeons.models import Pigeon

from . import seo

URLS_PER_FILE = 10000  # 5.000 palomas × 2 idiomas; Google admite hasta 50.000 por archivo


class _PerLanguage:
    """Las palomas × los idiomas, sin cargarlas todas en memoria.

    Django, con i18n, convierte todos los elementos en una lista (palomas × idiomas) antes de paginar: con millones
    de palomas eso no cabe. Esto le da al paginador lo mismo (cuántos hay y un trozo), consultando solo el trozo."""

    def __init__(self, queryset, languages):
        self.queryset, self.languages = queryset, list(languages)

    def count(self):
        return self.queryset.count() * len(self.languages)

    def __len__(self):
        return self.count()

    def __getitem__(self, index):
        if not isinstance(index, slice) or index.step not in (None, 1):
            raise TypeError("Solo se puede pedir un trozo seguido.")
        n = len(self.languages)
        start = index.start or 0
        stop = index.stop if index.stop is not None else self.count()
        first = start // n
        objects = list(self.queryset[first: -(-stop // n)])
        pairs = [(obj, lang) for obj in objects for lang in self.languages]
        return pairs[start - first * n: stop - first * n]


class _Bilingual(Sitemap):
    i18n = True
    languages = ["es", "en"]
    alternates = True
    x_default = True
    limit = URLS_PER_FILE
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


class PigeonSitemap(_Bilingual):
    changefreq = "weekly"
    priority = 0.6

    def items(self):
        # Una anilla con «/» no tiene dirección propia (no cabe en /paloma/<anilla>/): no se lista.
        return (Pigeon.objects.filter(ranking_hidden=False, score_results__gt=0).exclude(ring__contains="/")
                .annotate(modified=Greatest("updated_at", "score_updated_at"))
                .only("ring", "updated_at", "score_updated_at").order_by("id"))

    def _items(self):
        return _PerLanguage(self.items(), self.languages)

    def location(self, item):
        return reverse("web:pigeon", args=[item.ring])

    def lastmod(self, item):
        return item.modified or item.updated_at

    def get_latest_lastmod(self):
        return self.items().aggregate(last=Max("modified"))["last"]


class DirectorySitemap(_Bilingual):
    """El directorio: las listas de cada lugar que tiene fichas y la ficha de cada one loft y club publicados."""

    changefreq = "weekly"

    def items(self):
        from directory.models import Listing

        places, items = set(), []
        listings = list(Listing.objects.filter(status=Listing.Status.PUBLISHED).order_by("kind", "id"))
        for listing in listings:
            for place in ((), (listing.country,), (listing.country, listing.region_slug),
                          (listing.country, listing.region_slug, listing.city_slug)):
                if all(place) and (listing.kind, place) not in places:
                    places.add((listing.kind, place))
                    items.append(((listing.kind, *place), listing.reviewed_at, 0.7))
        items += [(listing, listing.reviewed_at, 0.6) for listing in listings]
        for kind in Listing.Kind.values:  # la raíz de cada directorio existe aunque todavía no tenga fichas
            if (kind, ()) not in places:
                items.append(((kind,), None, 0.7))
        return items

    def location(self, item):
        from . import directory

        target = item[0]
        if isinstance(target, tuple):
            return directory.index_url(*target)
        return reverse("web:listing", args=[target.kind, target.slug])

    def lastmod(self, item):
        return item[1]

    def priority(self, item):
        return item[2]


SITEMAPS = {"paginas": StaticPagesSitemap, "palomas": PigeonSitemap, "directorio": DirectorySitemap}
