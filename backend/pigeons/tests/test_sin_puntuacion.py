"""Puntuación solo con datos suficientes, y una carrera perdida cuenta en la media."""
from datetime import date

from django.core.cache import cache
from django.test import TestCase

from pigeons.models import Pigeon
from pigeons.scoring import compute_score, update_score
from races.models import Race, Result


def race(n, field_size=1000):
    return Race.objects.create(name=f"Carrera {n}", date=date(2026, 9, n), country="US", tier="hotspot",
                               field_size=field_size, permission="allowed", source_status="imported")


class ScoredTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_one_race_is_not_enough(self):
        bird = Pigeon.objects.create(ring="US-25-00001", link_status="verified")
        Result.objects.create(race=race(1), pigeon=bird, rank=1)
        update_score(bird)
        bird.refresh_from_db()
        self.assertFalse(bird.scored)
        self.assertIsNone(bird.shown_score)
        from accounts.models import User

        self.client.force_login(User.objects.create_user(email="ver@example.com", password="x-clave-larga-123", name="Ver"))
        self.assertContains(self.client.get(f"/paloma/{bird.ring}/"), "Sin puntuación: aún no tiene")

    def test_two_races_give_a_score_and_a_lost_race_counts(self):
        bird = Pigeon.objects.create(ring="US-25-00001", link_status="verified")
        Result.objects.create(race=race(1), pigeon=bird, rank=1)
        Result.objects.create(race=race(2), pigeon=bird, rank=None)  # perdida: también es una carrera
        update_score(bird)
        bird.refresh_from_db()
        self.assertTrue(bird.scored)

    def test_lost_race_lowers_the_average(self):
        bird = Pigeon.objects.create(ring="US-25-00001", link_status="verified")
        for n in (1, 2, 3):
            Result.objects.create(race=race(n), pigeon=bird, rank=10)
        three = compute_score(bird).score
        Result.objects.create(race=race(4), pigeon=bird, rank=None)  # la cuarta se perdió
        four = compute_score(bird).score
        self.assertLess(four, three)  # la perdida no suma y entra en la media de las 4

    def test_breeder_that_never_raced_scores_through_two_children(self):
        sire = Pigeon.objects.create(ring="US-20-00001", sex="M", link_status="verified")
        for i in (1, 2):
            child = Pigeon.objects.create(ring=f"US-25-0000{i}", sire=sire, link_status="verified")
            Result.objects.create(race=race(i), pigeon=child, rank=5)
        update_score(sire)
        sire.refresh_from_db()
        self.assertTrue(sire.scored)

    def test_breeder_with_one_child_raced_has_no_score(self):
        sire = Pigeon.objects.create(ring="US-20-00001", sex="M", link_status="verified")
        child = Pigeon.objects.create(ring="US-25-00001", sire=sire, link_status="verified")
        Result.objects.create(race=race(1), pigeon=child, rank=5)
        Result.objects.create(race=race(2), pigeon=child, rank=5)
        update_score(sire)
        sire.refresh_from_db()
        self.assertFalse(sire.scored)
