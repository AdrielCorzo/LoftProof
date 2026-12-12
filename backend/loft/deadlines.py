"""Fechas de cada región: cría, temporada de pichones, adultas y cierre de declaraciones, con los días que
faltan. El panel enseña las regiones del criador; la página «Regiones», todas.

La hora de corte es la medianoche (hora del sitio, settings.TIME_ZONE) del primer día de la temporada
de pichones: lo declarado antes cuenta para el ranking de la región; lo de después, no.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from pigeons.models import Region


@dataclass(frozen=True)
class RegionDates:
    region: Region
    year: int  # año de las anillas de los pichones
    deadline: date  # primer día de la temporada de pichones: hay que declarar ANTES
    breeding: tuple[date, date]
    young: tuple[date, date]
    old: tuple[date, date]  # primera temporada de adultas de esos pichones
    today: date

    @property
    def last_day(self) -> date:
        return self.deadline - timedelta(days=1)

    @property
    def is_open(self) -> bool:
        return self.today < self.deadline

    @property
    def days_left(self) -> int:
        return max(0, (self.deadline - self.today).days)

    @property
    def deadline_iso(self) -> str:
        """Medianoche del cierre con zona horaria, para el contador de la página."""
        moment = timezone.make_aware(datetime.combine(self.deadline, time.min), timezone.get_default_timezone())
        return moment.isoformat()


def dates_for(region: Region, year: int | None = None, today: date | None = None) -> RegionDates:
    """Fechas de la cosecha de ese año en la región. Sin año: la cosecha cuyo plazo sigue abierto."""
    today = today or timezone.localdate()
    year = year if year is not None else region.open_season(today)
    young = region.young_season(year)
    old_year = young[1].year
    if region.old_season(old_year)[0] <= young[1]:
        old_year += 1
    return RegionDates(region=region, year=year, deadline=region.deadline(year), breeding=region.breeding(year),
                       young=young, old=region.old_season(old_year), today=today)


def home_region(user) -> Region | None:
    """La región habitual de un criador: la de su última pareja, la de su país o la de por defecto."""
    if user is not None and user.is_authenticated:
        from .models import Pair

        last = (Pair.objects.filter(season__user=user, region__active=True).select_related("region")
                .order_by("-created_at", "-pk").first())
        if last:
            return last.region
        country = (getattr(user, "country", "") or "").lower()
        region = Region.available().filter(code=country).first() if country else None
        if region:
            return region
    return Region.default()


DASHBOARD_REGIONS = 6


def for_dashboard(user=None, today: date | None = None) -> list[RegionDates]:
    """Las regiones del criador (las de sus parejas, o la habitual si no tiene), con la cosecha que todavía
    se puede declarar. Las fechas de todas las regiones están en la página «Regiones»."""
    regions = []
    if user is not None and user.is_authenticated:
        from .models import Pair

        ids = (Pair.objects.filter(season__user=user, region__active=True).order_by()
               .values_list("region_id", flat=True).distinct())
        regions = list(Region.objects.filter(pk__in=list(ids)))
    if not regions:
        regions = [r for r in [home_region(user)] if r]
    cards = sorted((dates_for(region, today=today) for region in regions), key=lambda d: (d.deadline, d.region.code))
    return cards[:DASHBOARD_REGIONS]


def for_all(today: date | None = None) -> list[tuple[str, list[RegionDates]]]:
    """Todas las regiones disponibles por continente, cada una con su próxima fecha de cierre."""
    return [(label, [dates_for(region, today=today) for region in regions])
            for label, regions in Region.grouped(Region.available())]


def for_season(season, today: date | None = None) -> list[RegionDates]:
    """Las regiones de las parejas de ese año (o la de por defecto si no tiene parejas)."""
    ids = set(season.pairs.filter(region__isnull=False).values_list("region_id", flat=True))
    regions = list(Region.objects.filter(pk__in=ids)) if ids else [r for r in [home_region(season.user)] if r]
    return [dates_for(region, season.year, today) for region in regions]


def declared_late(entry, region: Region) -> bool:
    """¿Este pichón se puso en su pareja el día del cierre o después? Entonces no cuenta en el ranking."""
    if entry.declared_at is None:
        return True
    return timezone.localdate(entry.declared_at) >= region.deadline(entry.season.year)
