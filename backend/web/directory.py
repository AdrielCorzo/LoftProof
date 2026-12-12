"""Páginas del directorio (/one-loft/ y /clubes/): direcciones, filtros por país, estado y ciudad, y los textos
que cambian según sea un directorio de one loft o de clubes."""
from django.db.models import Count
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from directory import countries
from directory.models import Listing

PAGE_SIZE = 60


class KindConverter:
    """one-loft ↔ one_loft, clubes ↔ club. La dirección es la misma en español y en inglés."""

    regex = "one-loft|clubes"
    SLUGS = {"one-loft": Listing.Kind.ONE_LOFT, "clubes": Listing.Kind.CLUB}
    KINDS = {str(kind): slug for slug, kind in SLUGS.items()}

    def to_python(self, value):
        return str(self.SLUGS[value])

    def to_url(self, value):
        return self.KINDS.get(str(value), str(value))


class CountryConverter:
    """Código de país de 2 letras, en minúsculas en la dirección."""

    regex = "[a-z]{2}"

    def to_python(self, value):
        return value.upper()

    def to_url(self, value):
        return str(value).lower()


TEXTS = {
    Listing.Kind.ONE_LOFT: {
        "nav": gettext_lazy("One loft"),
        "h1": gettext_lazy("Directorio de derbies one loft"),
        "h1_place": gettext_lazy("Derbies one loft en %(place)s"),
        "title": gettext_lazy("Derbies one loft: percha, activación y premios (%(year)s)"),
        "title_place": gettext_lazy("Derbies one loft en %(place)s: costos y fechas (%(year)s)"),
        "description": gettext_lazy("Directorio de derbies one loft por país, estado y ciudad: palomas que aceptan, "
                                    "percha, activación, premios y fechas, revisado por LoftProof."),
        "empty": gettext_lazy("Todavía no hay ningún one loft revisado aquí."),
        "organizer": gettext_lazy("¿Tu one loft no aparece en nuestro directorio?"),
        "subject": gettext_lazy("Mi one loft no aparece en el directorio"),
    },
    Listing.Kind.CLUB: {
        "nav": gettext_lazy("Clubes"),
        "h1": gettext_lazy("Directorio de clubes de palomas mensajeras"),
        "h1_place": gettext_lazy("Clubes de palomas mensajeras en %(place)s"),
        "title": gettext_lazy("Clubes de palomas mensajeras: dónde y cómo unirte (%(year)s)"),
        "title_place": gettext_lazy("Clubes de palomas mensajeras en %(place)s (%(year)s)"),
        "description": gettext_lazy("Directorio de clubes de palomas mensajeras por país, estado y ciudad: dónde "
                                    "están, federación, combine y calendario, revisado por LoftProof."),
        "empty": gettext_lazy("Todavía no hay ningún club revisado aquí."),
        "organizer": gettext_lazy("¿Tu club no aparece en nuestro directorio?"),
        "subject": gettext_lazy("Mi club no aparece en el directorio"),
    },
}


def published(kind):
    return Listing.objects.filter(kind=kind, status=Listing.Status.PUBLISHED)


def index_url(kind, country="", region="", city=""):
    """La dirección del directorio para ese lugar: /one-loft/us/fl/ocala/."""
    if country and region and city:
        return reverse("web:directory_city", args=[kind, country, region, city])
    if country and region:
        return reverse("web:directory_region", args=[kind, country, region])
    if country:
        return reverse("web:directory_country", args=[kind, country])
    return reverse("web:directory", args=[kind])


def country_options(kind):
    rows = published(kind).order_by().values("country").annotate(n=Count("id"))
    options = [(row["country"].lower(), countries.country_name(row["country"]), row["n"]) for row in rows]
    return sorted(options, key=lambda option: option[1])


def region_options(kind, country):
    rows = (published(kind).filter(country=country).exclude(region_slug="").order_by()
            .values("region", "region_slug").annotate(n=Count("id")))
    options = [(row["region_slug"], countries.region_name(country, row["region"]), row["n"]) for row in rows]
    return sorted(options, key=lambda option: option[1])


def city_options(kind, country, region_slug):
    rows = (published(kind).filter(country=country, region_slug=region_slug).exclude(city_slug="").order_by()
            .values("city", "city_slug").annotate(n=Count("id")))
    options = {}
    for row in rows:  # la misma ciudad escrita de dos formas cuenta una vez
        name, n = options.get(row["city_slug"], (row["city"], 0))
        options[row["city_slug"]] = (name, n + row["n"])
    return sorted(((slug, name, n) for slug, (name, n) in options.items()), key=lambda option: option[1])


def scope(kind, country="", region="", city=""):
    """Lo que hace falta para pintar el directorio de un lugar. None si ese lugar no tiene ninguna ficha
    (la página no existe: así no se indexan páginas vacías)."""
    listings = published(kind)
    country_list = country_options(kind)
    regions, cities, place_parts = [], [], []
    if country:
        if country.lower() not in {code for code, _name, _n in country_list}:
            return None
        listings = listings.filter(country=country)
        regions = region_options(kind, country)
        place_parts.append(countries.country_name(country))
    if region:
        match = next((name for slug, name, _n in regions if slug == region), None)
        if match is None:
            return None
        listings = listings.filter(region_slug=region)
        cities = city_options(kind, country, region)
        place_parts.insert(0, match)
    if city:
        match = next((name for slug, name, _n in cities if slug == city), None)
        if match is None:
            return None
        listings = listings.filter(city_slug=city)
        place_parts.insert(0, match)
    return {
        "listings": listings.order_by("-partner", "country", "region", "city", "name"),
        "countries": country_list, "regions": regions, "cities": cities,
        "place": ", ".join(place_parts),
        "region_label": countries.profile(country).region_label if country else _("Estado o provincia"),
    }


def meta(kind, place):
    """(título, descripción, H1) de la página del directorio."""
    texts = TEXTS[kind]
    year = timezone.localdate().year
    if place:
        return (str(texts["title_place"]) % {"place": place, "year": year}, str(texts["description"]),
                str(texts["h1_place"]) % {"place": place})
    return str(texts["title"]) % {"year": year}, str(texts["description"]), str(texts["h1"])


def crumbs(kind, country="", region="", city="", scope_data=None):
    """[(nombre, dirección), …] desde el directorio hasta el lugar elegido."""
    trail = [(str(TEXTS[kind]["nav"]), index_url(kind))]
    if country:
        trail.append((countries.country_name(country), index_url(kind, country)))
    if region and scope_data:
        name = next(name for slug, name, _n in scope_data["regions"] if slug == region)
        trail.append((name, index_url(kind, country, region)))
    if city and scope_data:
        name = next(name for slug, name, _n in scope_data["cities"] if slug == city)
        trail.append((name, index_url(kind, country, region, city)))
    return trail


def questions(kind):
    """Preguntas frecuentes del directorio: [(número, pregunta, respuesta), …], como las de las demás páginas."""
    shared = [
        (_("¿Cómo revisa LoftProof cada ficha?"),
         _("Leemos la web oficial del organizador y anotamos de dónde sale cada dato: lugar, costos, fechas y "
           "carreras. La ficha lleva la fecha de la revisión y solo se publica si la información está completa.")),
        (_("¿Qué significa «Partner»?"),
         _("Un partner es un organizador que confirmó su ficha y comparte sus resultados con LoftProof. Esos "
           "resultados cuentan para la puntuación de las palomas y de sus familias.")),
        (_("¿Para qué sirve que los participantes suban su pedigrí antes de la inscripción?"),
         _("Si cada palomero declara en LoftProof sus parejas reproductoras y sus pichones antes de enviarlos o de "
           "que empiece la temporada, cada paloma que vuela queda con sus padres reales, comprobados con lo que "
           "declararon otros criadores. El ganador y las palomas que se subastan llegan con su pedigrí y con los "
           "resultados de sus padres, hermanos y primos. Para el palomero es gratis.")),
        (_("¿Cuesta aparecer en el directorio?"),
         _("No. Aparecer es gratis para el organizador y consultar el directorio es gratis para el palomero. "
           "LoftProof no organiza las carreras ni cobra por ellas.")),
    ]
    if kind == Listing.Kind.ONE_LOFT:
        own = [
            (_("¿Qué es la percha (perch fee) de un one loft?"),
             _("La percha es lo que se paga por cada pichón al enviarlo al derby. Cubre su cuidado y su "
               "entrenamiento y casi nunca se devuelve. Cada ficha indica cuánto es por paloma.")),
            (_("¿Qué se paga después de la carrera de activación?"),
             _("La activación: el segundo pago, el que da derecho a competir por los premios. Se paga después de la "
               "carrera o del entrenamiento de activación, solo por los pichones que siguen en el palomar. El "
               "pichón que no se activa deja de competir.")),
            (_("¿Los premios de un one loft están garantizados?"),
             _("Depende del derby. Unos garantizan los premios y otros los calculan según las palomas inscritas o "
               "activadas. La ficha lo indica cuando el organizador lo publica.")),
        ]
    else:
        own = [
            (_("¿Cómo me uno a un club de palomas mensajeras?"),
             _("Escribe al club por el contacto de su ficha. Lo habitual es hacerse socio del club y, a través de "
               "él, de la federación del país, que es la que entrega las anillas.")),
            (_("¿Qué es un combine?"),
             _("Un combine es una agrupación de clubes de la misma zona que sueltan juntos y comparten "
               "clasificación. La ficha indica con cuál vuela el club.")),
        ]
    return [(number, question, answer) for number, (question, answer) in enumerate(own + shared, start=1)]
