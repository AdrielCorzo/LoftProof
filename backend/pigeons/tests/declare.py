"""Ayuda para las pruebas: declarar pichones en una pareja del palomar, en una región y en una fecha."""
from datetime import date, datetime, time

from django.utils import timezone

from accounts.models import User
from pigeons.models import Region


def us() -> Region:
    return Region.objects.get(code="us")


def breeder(email="criador@example.com") -> User:
    return User.objects.filter(email=email).first() or User.objects.create_user(
        email, "clave-criador-12345", name="Criador", loft_name="Palomar Prueba", email_verified=True)


def moment(day: date):
    return timezone.make_aware(datetime.combine(day, time(12)))


def declare(sire, dam, kids, year, on=None, user=None, region=None):
    """Pone los pichones en la pareja (sire × dam) del año, declarados el día `on` (1 de marzo por defecto)."""
    from loft.models import Pair, Season, SeasonBird

    user = user or breeder()
    region = region or us()
    season = Season.objects.get_or_create(user=user, year=year)[0]
    pair = Pair.objects.filter(season=season, sire=sire, dam=dam).first()
    if pair is None:
        number = season.pairs.count() + 1
        pair = Pair.objects.create(season=season, number=number, sire=sire, dam=dam, region=region)
    when = moment(on or date(year, 3, 1))
    for kid in kids:
        SeasonBird.objects.update_or_create(
            season=season, pigeon=kid,
            defaults={"category": SeasonBird.Category.YOUNG, "pair": pair, "declared_at": when})
    return pair
