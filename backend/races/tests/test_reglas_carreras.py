"""Reglas de las carreras para la puntuación: duplicadas, perdidas no publicadas, 5 días y entrenamientos."""
from datetime import date, timedelta
from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from pigeons.models import Pigeon
from races import duplicates, lost
from races.ingest import run_job
from races.models import ImportJob, Race, Result, ResultSource


def table(rows):
    body = "".join(f"<tr><td>{rank}</td><td>Loft</td><td>{ring}</td></tr>" for rank, ring in rows)
    return f"<table><tr><th>Pos</th><th>Fancier</th><th>Ring</th></tr>{body}</table>"


def rings(n, start=1):
    return [f"US-25-{i:05d}" for i in range(start, start + n)]


class Base(TestCase):
    def setUp(self):
        self.derby_site = ResultSource.objects.create(name="Derby Web", base_url="https://derby.example.com",
                                                      permission=Race.Permission.ALLOWED, enabled=True)
        self.aggregator = ResultSource.objects.create(name="Agregador", base_url="https://agg.example.com",
                                                      permission=Race.Permission.ALLOWED, enabled=True)

    def job(self, source, url, name, day, tier=Race.Tier.HOTSPOT, organizer="Derby X", **extra):
        data = {"source": source, "url": url, "race_name": name, "race_date": day, "tier": tier, "country": "us",
                "organizer": organizer, "distance_km": Decimal("400.0")}
        data.update(extra)
        return ImportJob.objects.create(**data)

    def load(self, job, rows):
        return run_job(job, fetcher=lambda u, b: table(rows))


class DuplicateTests(Base):
    def test_same_race_from_two_websites_counts_once(self):
        day = date(2026, 10, 1)
        published = list(enumerate(rings(150), start=1))
        first = self.load(self.job(self.derby_site, "https://derby.example.com/final.html", "Derby X Final", day,
                                  tier=Race.Tier.FINAL), published)
        second = self.load(self.job(self.aggregator, "https://agg.example.com/r/991.html", "DERBY X - FINAL RACE", day,
                                   tier=Race.Tier.FINAL, organizer="Agregador"), published)
        original, copy = first.race, second.race
        copy.refresh_from_db()
        self.assertEqual(copy.duplicate_of, original)
        self.assertEqual(copy.source_status, Race.SourceStatus.EXCLUDED)  # fuera de todas las puntuaciones
        self.assertEqual(second.stats["duplicate_of"], original.pk)

    def test_two_different_races_same_day_are_not_duplicates(self):
        day = date(2026, 10, 1)
        a = self.load(self.job(self.derby_site, "https://derby.example.com/a.html", "Club A", day),
                     list(enumerate(rings(150), start=1))).race
        b = self.load(self.job(self.aggregator, "https://agg.example.com/b.html", "Club B", day, organizer="B"),
                     list(enumerate(rings(150, start=500), start=1))).race
        b.refresh_from_db()
        self.assertIsNone(b.duplicate_of)
        self.assertFalse(duplicates.is_duplicate(a, b))

    def test_without_common_results_name_distance_and_field_decide(self):
        a = Race.objects.create(name="Golden Gate One Loft Final 2026", date=date(2026, 10, 1), country="US",
                                field_size=1800, distance_km=Decimal("563.3"))
        b = Race.objects.create(name="Golden Gate Final", date=date(2026, 10, 2), country="US", field_size=1810,
                                distance_km=Decimal("563.0"))
        c = Race.objects.create(name="Golden Gate Hot Spot 3", date=date(2026, 10, 1), country="US", field_size=1800,
                                distance_km=Decimal("320.0"))
        self.assertTrue(duplicates.is_duplicate(b, a))
        self.assertFalse(duplicates.is_duplicate(c, a))


class LostTests(Base):
    def test_birds_missing_from_the_next_derby_race_are_lost_there(self):
        hs1 = self.load(self.job(self.derby_site, "https://derby.example.com/hs1.html", "Derby X HS1",
                                date(2026, 9, 1)), list(enumerate(rings(150), start=1))).race
        # En la final solo salen las 120 primeras anillas: las otras 30 se perdieron.
        final = self.load(self.job(self.derby_site, "https://derby.example.com/final.html", "Derby X Final",
                                  date(2026, 10, 1), tier=Race.Tier.FINAL), list(enumerate(rings(120), start=1)))
        lost_rows = Result.objects.filter(race=final.race, inferred=True)
        self.assertEqual(lost_rows.count(), 30)
        self.assertTrue(all(r.rank is None for r in lost_rows))
        final.race.refresh_from_db()
        self.assertEqual(final.race.field_size, 150)  # el lote: las que llegaron más las perdidas
        self.assertFalse(Result.objects.filter(race=hs1, inferred=True).exists())

    def test_no_inference_when_the_site_publishes_its_lost_birds(self):
        self.load(self.job(self.derby_site, "https://derby.example.com/hs1.html", "Derby X HS1", date(2026, 9, 1)),
                 list(enumerate(rings(150), start=1)))
        final_rows = [*enumerate(rings(120), start=1), ("", rings(1, start=121)[0])]  # una perdida publicada
        final = self.load(self.job(self.derby_site, "https://derby.example.com/final.html", "Derby X Final",
                                  date(2026, 10, 1), tier=Race.Tier.FINAL), final_rows)
        self.assertFalse(Result.objects.filter(race=final.race, inferred=True).exists())

    def test_a_bird_that_appears_later_was_not_lost(self):
        hs1 = Race.objects.create(name="HS1", date=date(2026, 9, 1), country="US", tier="hotspot", field_size=150,
                                  source=self.derby_site, organizer="Derby X")
        hs2 = Race.objects.create(name="HS2", date=date(2026, 9, 15), country="US", tier="hotspot", field_size=150,
                                  source=self.derby_site, organizer="Derby X")
        final = Race.objects.create(name="Final", date=date(2026, 10, 1), country="US", tier="final", field_size=150,
                                    source=self.derby_site, organizer="Derby X")
        a, b, c = (Pigeon.objects.create(ring=r) for r in rings(3))
        for race in (hs1, hs2, final):
            Result.objects.create(race=race, pigeon=a, rank=1)
        Result.objects.create(race=hs1, pigeon=b, rank=2)
        Result.objects.create(race=final, pigeon=b, rank=2)  # no salió en HS2, pero corrió la final
        Result.objects.create(race=hs1, pigeon=c, rank=3)  # no vuelve a aparecer: perdida en HS2
        lost.infer_lost(final)
        self.assertEqual(list(Result.objects.filter(inferred=True).values_list("race_id", "pigeon_id")),
                         [(hs2.pk, c.pk)])


class WindowAndTrainingTests(Base):
    def test_results_update_for_5_days_then_close(self):
        today = timezone.localdate()
        recent = self.load(self.job(self.derby_site, "https://derby.example.com/r.html", "Race 7",
                                   today - timedelta(days=3), tier=Race.Tier.CLUB),
                          list(enumerate(rings(120), start=1)))
        old = self.load(self.job(self.derby_site, "https://derby.example.com/o.html", "Race 2",
                                today - timedelta(days=20), tier=Race.Tier.CLUB),
                       list(enumerate(rings(120), start=1)))
        call_command("actualizar_recientes", stdout=open("/dev/null", "w"))
        recent.refresh_from_db()
        old.refresh_from_db()
        self.assertEqual(recent.status, ImportJob.Status.QUEUED)  # se vuelve a leer
        self.assertEqual(old.status, ImportJob.Status.DONE)
        again = self.load(self.job(self.derby_site, "https://derby.example.com/o.html", "Race 2",
                                  today - timedelta(days=20), tier=Race.Tier.CLUB),
                         list(enumerate(rings(130), start=1)))
        self.assertTrue(again.stats.get("closed"))  # pasaron más de 5 días: no se toca
        self.assertEqual(Result.objects.filter(race=old.race).count(), 120)

    def test_training_flights_never_count(self):
        job = self.load(self.job(self.derby_site, "https://derby.example.com/t.html", "Training toss 3",
                                date(2026, 9, 1), tier=Race.Tier.CLUB), list(enumerate(rings(120), start=1)))
        self.assertEqual(job.status, ImportJob.Status.BLOCKED)
        self.assertFalse(Race.objects.exists())

    def test_short_flights_never_count(self):
        job = self.load(self.job(self.derby_site, "https://derby.example.com/s.html", "Race 1", date(2026, 9, 1),
                                tier=Race.Tier.CLUB, distance_km=Decimal("120.0")),
                       list(enumerate(rings(120), start=1)))
        self.assertEqual(job.status, ImportJob.Status.BLOCKED)

    def test_review_command_excludes_saved_training_races(self):
        race = Race.objects.create(name="Loft fly 2", date=date(2026, 9, 1), country="US", field_size=200)
        call_command("revisar_carreras", stdout=open("/dev/null", "w"))
        race.refresh_from_db()
        self.assertEqual(race.source_status, Race.SourceStatus.EXCLUDED)
