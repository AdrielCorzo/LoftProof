"""Qué carreras corrieron en cada ficha del directorio (ListingRace).

Se unen solas las que subió el organizador (al importarlas) y las que tienen el mismo organizador que el nombre de
la ficha o cuya página de resultados empieza por la página de resultados de la ficha, siempre en el mismo país.
Las demás se unen a mano en el panel (Directorio → Carreras de las fichas). Una carrera ya unida no se mueve sola.

Qué lo dispara: el temporizador diario del directorio (`manage.py unir_carreras`) y la acción «Buscar sus
carreras» de la lista de fichas. Ejecutarlo dos veces no repite nada.
"""
from urllib.parse import urlsplit

from django.core.cache import cache
from django.db.models import Q

from ledger.services import append
from pigeons.models import Pigeon
from races.models import Race, Result

from .models import Listing, ListingRace


def _prefix(url):
    """La página de resultados sin «www.», sin consulta y sin barra final, para compararla por el principio."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/")
    return f"{host}{path}" if host and path else ""


def candidates(listing):
    """Carreras del mismo país sin ficha que parecen de este organizador."""
    if not listing.is_public:
        return Race.objects.none()
    match = Q(organizer__iexact=listing.name.strip())
    races = Race.objects.filter(country=listing.country, listing_link__isnull=True, duplicate_of__isnull=True)
    prefix = _prefix(listing.results_url)
    found = list(races.filter(match))
    if prefix:
        host = prefix.split("/", 1)[0]
        for race in races.filter(source_url__icontains=host).exclude(pk__in=[r.pk for r in found]):
            if _prefix(race.source_url).startswith(prefix):
                found.append(race)
    return found


def link(listing, race, source=ListingRace.Source.AUTO, by=None):
    obj, created = ListingRace.objects.get_or_create(race=race, defaults={"listing": listing, "source": source})
    if created:
        append(action="directory.race.link", actor=by, object_type=race._meta.label, object_id=str(race.pk),
               summary=f"Carrera «{race}» unida a la ficha «{listing.name}» ({obj.get_source_display().lower()})")
    return created


def link_listing(listing, by=None):
    """Une a la ficha las carreras que le corresponden. Devuelve cuántas unió."""
    return sum(link(listing, race, by=by) for race in candidates(listing))


def link_all():
    return sum(link_listing(listing) for listing in Listing.objects.filter(status=Listing.Status.PUBLISHED))


def partner_flew(user, pigeon) -> bool:
    """La paloma corrió en una carrera de una ficha Partner publicada que gestiona esta cuenta."""
    if not user or not user.is_authenticated:
        return False
    return Result.objects.filter(
        pigeon=pigeon, race__listing_link__listing__account=user, race__listing_link__listing__partner=True,
        race__listing_link__listing__status=Listing.Status.PUBLISHED).exists()


TOP = 10  # «primeras de la final»
STATS_SECONDS = 3600


def pedigree_stats(listing):
    """Cuántas palomas que corrieron en las carreras de la ficha tienen padre y madre en LoftProof, y cuántas de
    las TOP primeras de sus finales. None si la ficha todavía no tiene carreras unidas. Se guarda una hora."""
    key = f"loftproof:listing-pedigrees:{listing.pk}"
    stats = cache.get(key)
    if stats is None:
        flew = Pigeon.objects.filter(results__race__listing_link__listing=listing).distinct()
        top = flew.filter(results__race__listing_link__listing=listing, results__race__tier=Race.Tier.FINAL,
                          results__rank__lte=TOP)
        with_parents = Q(sire__isnull=False, dam__isnull=False)
        stats = {"total": flew.count(), "with_parents": flew.filter(with_parents).count(),
                 "top": top.count(), "top_with_parents": top.filter(with_parents).count()}
        cache.set(key, stats, STATS_SECONDS)
    if not stats["total"]:
        return None
    stats["percent"] = round(100 * stats["with_parents"] / stats["total"])
    return stats
