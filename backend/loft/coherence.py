"""Revisión de coherencia de lo que declaran los criadores (panel de administración).

Ninguna de estas señales prueba un fraude por sí sola: son casos para mirar. Cada comprobación devuelve
cuántos casos hay y los primeros (con enlace al panel).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from django.db.models import Count, F, Min, Q
from django.db.models.functions import TruncDate
from django.urls import reverse

from pigeons.scoring import get_params

from .models import Pair, SeasonBird

LIMIT = 100


@dataclass
class Check:
    key: str
    title: str
    help: str
    count: int = 0
    rows: list = field(default_factory=list)  # [(texto, url del panel)]


def _admin(model, pk):
    return reverse(f"admin:{model}_change", args=[pk])


def _young():
    return SeasonBird.objects.filter(category=SeasonBird.Category.YOUNG, pair__isnull=False)


def _bird_row(entry):
    return (f"{entry.pigeon.ring_display} · {entry.season.year} · {entry.season.user.display_name} · "
            f"pareja {entry.pair.number}", _admin("loft_seasonbird", entry.pk))


def too_many_young() -> Check:
    limit = get_params().max_young_per_pair
    qs = (Pair.objects.annotate(n=Count("youngsters")).filter(n__gt=limit)
          .select_related("season__user", "sire", "dam").order_by("-n"))
    check = Check("muchos", f"Parejas con más de {limit} pichones en un año",
                  "Más pichones de los que suele criar una pareja en un año (el límite está en Parámetros de la "
                  "puntuación). Puede ser una pareja con nodrizas "
                  "o un error al apuntar los padres.")
    check.count = qs.count()
    check.rows = [(f"{p.season.year} · {p.season.user.display_name} · pareja {p.number}: {p.sire.ring} × "
                   f"{p.dam.ring} · {p.n} pichones", _admin("loft_pair", p.pk)) for p in qs[:LIMIT]]
    return check


def wrong_year() -> Check:
    qs = (_young().filter(pigeon__year__isnull=False).exclude(pigeon__year=F("season__year"))
          .select_related("pigeon", "season__user", "pair").order_by("-season__year"))
    check = Check("anio", "Pichones con anilla de otro año",
                  "El año de la anilla no coincide con el año del palomar donde se declaró como pichón.")
    check.count = qs.count()
    check.rows = [_bird_row(e) for e in qs[:LIMIT]]
    return check


def two_pairs() -> Check:
    rows = (_young().values("pigeon_id", "pigeon__ring")
            .annotate(sires=Count("pair__sire", distinct=True), dams=Count("pair__dam", distinct=True))
            .filter(Q(sires__gt=1) | Q(dams__gt=1)).order_by("pigeon__ring"))
    check = Check("dos", "Pichones declarados en dos parejas distintas",
                  "La misma anilla figura como hija de parejas diferentes (puede ser en cuentas distintas).")
    check.count = rows.count()
    check.rows = [(r["pigeon__ring"], _admin("pigeons_pigeon", r["pigeon_id"])) for r in rows[:LIMIT]]
    return check


def parents_mismatch() -> Check:
    qs = (_young().filter(pigeon__sire__isnull=False, pigeon__dam__isnull=False)
          .filter(~Q(pigeon__sire_id=F("pair__sire_id")) | ~Q(pigeon__dam_id=F("pair__dam_id")))
          .select_related("pigeon", "season__user", "pair").order_by("-season__year"))
    check = Check("padres", "Pichones con otros padres en LoftProof",
                  "La pareja donde se declaró no coincide con los padres registrados de la paloma. No cuentan "
                  "para el ranking hasta que se aclare.")
    check.count = qs.count()
    check.rows = [_bird_row(e) for e in qs[:LIMIT]]
    return check


def declared_after_results() -> Check:
    qs = (_young().annotate(first_race=Min("pigeon__results__race__date"))
          .filter(first_race__isnull=False, first_race__lt=TruncDate("declared_at"))
          .select_related("pigeon", "season__user", "pair").order_by("-declared_at"))
    check = Check("tarde", "Pichones declarados después de su primera carrera",
                  "Se pusieron en la pareja cuando ya tenían resultados. Esas carreras no cuentan para la "
                  "pareja; muchos casos en una misma cuenta pueden indicar que se declaran solo los buenos.")
    check.count = qs.count()
    check.rows = [_bird_row(e) for e in qs[:LIMIT]]
    return check


def without_region() -> Check:
    qs = Pair.objects.filter(region__isnull=True).select_related("season__user", "sire", "dam").order_by(
        "-season__year")
    check = Check("region", "Parejas sin región",
                  "No entran en ningún ranking. Ponles la región desde el panel si el criador lo pide.")
    check.count = qs.count()
    check.rows = [(f"{p.season.year} · {p.season.user.display_name} · pareja {p.number}",
                   _admin("loft_pair", p.pk)) for p in qs[:LIMIT]]
    return check


def all_checks() -> list[Check]:
    return [declared_after_results(), too_many_young(), two_pairs(), parents_mismatch(), wrong_year(),
            without_region()]
