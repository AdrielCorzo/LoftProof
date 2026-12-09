"""Desempate del ranking de palomas: confianza → carrera con más palomas → puesto en la final. Nunca la anilla."""
from datetime import date

from django.core.cache import cache
from django.test import TestCase

from pigeons.models import RANKING_ORDER, Pigeon
from pigeons.scoring import compute_score, update_score
from races.models import Race, Result


def race(name, field_size, tier="hotspot", day=1):
    return Race.objects.create(name=name, date=date(2026, 9, day), country="US", tier=tier, field_size=field_size,
                               permission="allowed", source_status="imported")


class TieFieldsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.bird = Pigeon.objects.create(ring="AU-25-0001", link_status="verified")

    def tearDown(self):
        cache.clear()

    def test_biggest_field_and_final_rank(self):
        Result.objects.create(race=race("Hot spot 1", 3000), pigeon=self.bird, rank=40)
        Result.objects.create(race=race("Final", 2000, tier="final", day=20), pigeon=self.bird, rank=5)
        result = compute_score(self.bird)
        self.assertEqual(result.tie_field, 3000)
        self.assertEqual(result.tie_final_rank, 5)

    def test_lost_in_final_counts_for_field_but_not_rank(self):
        Result.objects.create(race=race("Final", 2500, tier="final"), pigeon=self.bird, rank=None)
        result = compute_score(self.bird)
        self.assertEqual(result.tie_field, 2500)  # compitió contra 2.500 aunque se perdió
        self.assertIsNone(result.tie_final_rank)

    def test_small_races_do_not_count(self):
        Result.objects.create(race=race("Club", 60, tier="club"), pigeon=self.bird, rank=1)  # menos de 100 palomas
        self.assertEqual(compute_score(self.bird).tie_field, 0)

    def test_relatives_results_do_not_count(self):
        child = Pigeon.objects.create(ring="AU-26-0001", sire=self.bird, link_status="verified")
        Result.objects.create(race=race("Final", 5000, tier="final"), pigeon=child, rank=1)
        result = compute_score(self.bird)
        self.assertEqual((result.tie_field, result.tie_final_rank), (0, None))

    def test_update_score_saves_them(self):
        Result.objects.create(race=race("Final", 1800, tier="final"), pigeon=self.bird, rank=12)
        update_score(self.bird)
        self.bird.refresh_from_db()
        self.assertEqual((self.bird.tie_field, self.bird.tie_final_rank), (1800, 12))


class RankingOrderTests(TestCase):
    def make(self, ring, tie_field, tie_final_rank, confidence=0.5):
        return Pigeon.objects.create(ring=ring, score=80.0, score_confidence=confidence, tie_field=tie_field,
                                     tie_final_rank=tie_final_rank).pk

    def order(self):
        return list(Pigeon.objects.order_by(*RANKING_ORDER).values_list("pk", flat=True))

    def test_confidence_first(self):
        low = self.make("AU-25-0001", 5000, 1, confidence=0.4)
        high = self.make("AU-25-0002", 100, None, confidence=0.6)
        self.assertEqual(self.order(), [high, low])

    def test_bigger_field_wins_not_the_ring(self):
        small = self.make("AU-25-0001", 1200, 1)
        big = self.make("AU-25-0009", 4000, 300)
        self.assertEqual(self.order(), [big, small])

    def test_same_competition_better_final_wins(self):
        twenty_fifth = self.make("AU-25-0001", 3000, 25)
        fourth = self.make("AU-25-0009", 3000, 4)
        lost = self.make("AU-25-0005", 3000, None)  # se perdió en la final: detrás
        self.assertEqual(self.order(), [fourth, twenty_fifth, lost])
