"""Repasa las carreras ya guardadas con las reglas de puntuación (se puede ejecutar las veces que haga falta):

1. Entrenamientos y vuelos de 100 millas o menos: quedan excluidos (solo cuentan las carreras).
2. Duplicadas: la misma carrera importada de dos webs cuenta una sola vez (races/duplicates.py).
3. Perdidas que la web no publica: se deducen en cada derby (races/lost.py).

Las palomas afectadas quedan pendientes de recalcular (el temporizador lo hace cada hora, por lotes) y las
parejas también.

  python manage.py revisar_carreras             # aplica los cambios
  python manage.py revisar_carreras --simular   # solo cuenta lo que cambiaría
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from pigeons.models import PairScore, Pigeon
from races import duplicates, lost
from races.crawl import TRAINING, min_distance_km
from races.models import Race, Result


class Command(BaseCommand):
    help = "Excluye entrenamientos y duplicadas y deduce las perdidas de los derbies."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="No guarda nada.")

    def handle(self, *args, **o):
        changed_races: set[int] = set()
        training = [r.pk for r in Race.objects.exclude(source_status=Race.SourceStatus.EXCLUDED).only("id", "name")
                    if TRAINING.search(r.name)]
        short = list(Race.objects.exclude(source_status=Race.SourceStatus.EXCLUDED)
                     .filter(distance_km__lte=min_distance_km()).values_list("id", flat=True))
        found_duplicates, inferred = 0, 0
        with transaction.atomic():
            Race.objects.filter(pk__in=training + short).update(source_status=Race.SourceStatus.EXCLUDED)
            changed_races |= set(training) | set(short)
            for race in Race.objects.exclude(source_status=Race.SourceStatus.EXCLUDED, duplicate_of__isnull=True) \
                    .order_by("pk").iterator():
                before = race.duplicate_of_id
                original = duplicates.check(race)
                if (original.pk if original else None) != before:
                    changed_races.add(race.pk)
                found_duplicates += bool(original)
            seen_derbies = set()
            for race in Race.objects.filter(tier__in=lost.DERBY_TIERS, duplicate_of__isnull=True).exclude(
                    source_status=Race.SourceStatus.EXCLUDED).order_by("date"):
                key = (race.source_id, race.organizer, race.date.year)
                if key in seen_derbies:
                    continue
                seen_derbies.add(key)
                affected = lost.infer_lost(race)
                inferred += len(affected)
                if affected:
                    changed_races |= {r.pk for r in lost.derby_races(race)}
            pigeons = Result.objects.filter(race_id__in=changed_races).values("pigeon_id")
            pending = Pigeon.objects.filter(Q(pk__in=pigeons) | Q(children_as_sire__in=pigeons)
                                            | Q(children_as_dam__in=pigeons)).distinct()
            n_pending = pending.count()
            if o["simular"]:
                transaction.set_rollback(True)
            else:
                Pigeon.objects.filter(pk__in=pending.values("pk")).update(score_updated_at=None)
                if changed_races:
                    PairScore.objects.update(stale=True)
        verb = "Se cambiarían" if o["simular"] else "Hecho"
        self.stdout.write(self.style.SUCCESS(
            f"{verb}: entrenamientos o cortas excluidas {len(training) + len(short)}, duplicadas {found_duplicates}, "
            f"palomas con perdidas deducidas {inferred}, palomas a recalcular {n_pending}."))
