"""Lote sin tope, puntuación por distancia (cortes de la AU) y las dos puntuaciones de las parejas."""
from datetime import date

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from pigeons.models import PairScore, Pigeon, ScoringConfig
from pigeons.pairs import compute_pair, save_pair
from pigeons.scoring import Params, distance_band, lot_factor, update_score
from races.models import Race, Result
from web import ranking

from .declare import declare, us

TODAY = date(2026, 12, 7)
KM = 1.609344


def race(name, tier, field, miles, day=date(2026, 9, 1)):
    return Race.objects.create(name=name, date=day, country="US", tier=tier, field_size=field,
                               distance_km=round(miles * KM, 1), permission="allowed", source_status="imported")


class LotAndDistanceTests(TestCase):
    def test_lot_has_no_cap_by_default(self):
        params = Params.defaults()
        self.assertAlmostEqual(lot_factor(1000, params), 1.0)
        self.assertAlmostEqual(lot_factor(10000, params), 4 / 3, places=4)  # derby de 10.000 vale más
        self.assertAlmostEqual(lot_factor(100, params), 2 / 3, places=4)
        self.assertGreater(lot_factor(50000, params), lot_factor(10000, params))
        from dataclasses import replace

        self.assertEqual(lot_factor(10000, replace(params, field_cap=1.0)), 1.0)

    def test_distance_bands_follow_au_cuts(self):
        self.assertEqual(distance_band(round(120 * KM, 1)), "sprint")
        self.assertEqual(distance_band(round(249 * KM, 1)), "sprint")
        self.assertEqual(distance_band(round(250 * KM, 1)), "middle")
        self.assertEqual(distance_band(round(349 * KM, 1)), "middle")
        self.assertEqual(distance_band(round(350 * KM, 1)), "long")
        self.assertIsNone(distance_band(None))

    def test_pigeon_gets_general_and_distance_scores(self):
        bird = Pigeon.objects.create(ring="US-25-0001", link_status="verified")
        Result.objects.create(race=race("Club 300", "club", 500, 300), pigeon=bird, rank=1)
        Result.objects.create(race=race("Final 400", "final", 5000, 400), pigeon=bird, rank=4000)
        no_distance = Race.objects.create(name="Sin distancia", date=date(2026, 8, 1), country="US", tier="club",
                                          field_size=300, permission="allowed", source_status="imported")
        Result.objects.create(race=no_distance, pigeon=bird, rank=1)
        update_score(bird, today=TODAY)
        bird.refresh_from_db()
        self.assertIsNone(bird.score_sprint)  # sin carreras de velocidad: «—»
        self.assertGreater(bird.score_middle, 50)  # ganó la de medio fondo
        self.assertLess(bird.score_long, 50)  # quedó atrás en la de fondo
        self.assertNotEqual(round(bird.score, 4), round(bird.score_middle, 4))  # la general las junta todas
        page = self.client.get(reverse("web:pigeon", args=[bird.ring]))
        self.assertContains(page, "Medio fondo")
        self.assertContains(page, "Velocidad")


class TwoPairScoresTests(TestCase):
    """El ejemplo del criador: 4 pichones, 2 al derby (uno el 500 de 5000 en la final y otro perdido) y 2 al
    club (350 millas: el 10 y el 100 de 500)."""

    def setUp(self):
        cache.clear()
        mk = Pigeon.objects.create
        self.sire, self.dam = mk(ring="US-22-1000", sex="M"), mk(ring="US-22-1001", sex="H")
        kids = [mk(ring=f"US-26-20{i}", year=2026, sire=self.sire, dam=self.dam, link_status="verified")
                for i in range(4)]
        final = race("Final", "final", 5000, 350)
        club = race("Club 350", "club", 500, 350, day=date(2026, 10, 3))
        Result.objects.create(race=final, pigeon=kids[0], rank=500)
        Result.objects.create(race=final, pigeon=kids[1], rank=None)  # se perdió en la final
        Result.objects.create(race=club, pigeon=kids[2], rank=10)
        Result.objects.create(race=club, pigeon=kids[3], rank=100)
        # Otra pareja con un solo pichón afortunado: no entra en el ranking (mínimo 2 pichones).
        self.b_sire, self.b_dam = mk(ring="US-22-3000", sex="M"), mk(ring="US-22-3001", sex="H")
        lucky = mk(ring="US-26-3002", year=2026, sire=self.b_sire, dam=self.b_dam, link_status="verified")
        Result.objects.create(race=final, pigeon=lucky, rank=1)
        declare(self.sire, self.dam, kids, 2026)
        declare(self.b_sire, self.b_dam, [lucky], 2026)
        self.region = us()
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        save_pair(self.b_sire.pk, self.b_dam.pk, TODAY)

    def tearDown(self):
        cache.clear()

    def test_two_general_scores(self):
        row = PairScore.objects.get(sire=self.sire, dam=self.dam, year=0, age="all")
        self.assertEqual((row.children_competed, row.children_returned), (4, 3))
        self.assertIsNotNone(row.score_returned)
        self.assertGreater(row.score_returned, row.score)  # sin el pichón perdido, la pareja sale mejor
        self.assertEqual(round(row.score_returned, 4), row.score_returned)
        year = PairScore.objects.get(sire=self.sire, dam=self.dam, year=2026, age="all")
        self.assertEqual((year.children_competed, year.children_returned), (4, 3))

    def test_minimum_two_youngsters_and_both_rankings(self):
        self.assertEqual([r.sire_id for r in ranking.ranked(self.region, listing=ranking.OPEN)], [self.sire.pk])
        self.assertEqual([r.sire_id for r in ranking.ranked(self.region, order=ranking.RETURNED,
                                                            listing=ranking.OPEN)], [self.sire.pk])
        row = PairScore.objects.get(sire=self.sire, dam=self.dam, year=0, age="all")
        self.assertEqual((ranking.position(row, listing=ranking.OPEN),
                          ranking.position(row, ranking.RETURNED, listing=ranking.OPEN)), (1, 1))
        lucky = PairScore.objects.get(sire=self.b_sire, year=0, age="all")
        self.assertIsNone(ranking.position(lucky, listing=ranking.OPEN))
        page = self.client.get(reverse("web:ranking"), {"orden": ranking.RETURNED, "lista": "abierto"})
        self.assertContains(page, "Sin perdidas")
        self.assertEqual(page.context["result"]["rows"][0].shown_score, row.score_returned)

    def test_returned_score_needs_two_youngsters_that_came_back(self):
        Result.objects.filter(pigeon__ring__in=["US-26-202", "US-26-203"]).update(rank=None)
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        row = PairScore.objects.get(sire=self.sire, dam=self.dam, year=0, age="all")
        self.assertEqual(row.children_returned, 1)
        self.assertIn(row.pk, [r.pk for r in ranking.ranked(self.region, listing=ranking.OPEN)])
        self.assertNotIn(row.pk, [r.pk for r in ranking.ranked(self.region, order=ranking.RETURNED,
                                                               listing=ranking.OPEN)])

    def test_all_time_pair_ranking_loses_ten_percent_a_year(self):
        old = race("Final 2021", "final", 5000, 400, day=date(2021, 9, 1))
        kid = Pigeon.objects.create(ring="US-21-4000", year=2021, sire=self.sire, dam=self.dam,
                                    link_status="verified")
        Result.objects.create(race=old, pigeon=kid, rank=1)
        declare(self.sire, self.dam, [kid], 2021)
        from dataclasses import replace

        base = Params.defaults()
        slow = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY, base)[(0, "all")]["score"]
        fast = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY,
                            replace(base, pair_decay=0.85))[(0, "all")]["score"]
        self.assertGreater(slow, fast)  # con −10 % al año el ganador de 2021 sigue pesando más que con −15 %
        by_year = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY, base)[(2021, "all")]
        self.assertEqual(by_year["children_competed"], 1)

    def test_pair_page_and_faq(self):
        page = self.client.get(reverse("web:pair", args=[self.sire.ring, self.dam.ring]))
        self.assertContains(page, "Sin perdidas")
        self.assertContains(page, "3 sin perderse")
        faq = self.client.get(reverse("web:faq"))
        for text in ("Velocidad", "Medio fondo", "Fondo", "350 millas o más", "log10(palomas)",
                     "Sin perdidas.", "al menos 2 pichones", "Falta un resultado de mi paloma",
                     "contact@", "10 %"):
            self.assertContains(faq, text)


class SupportAddsMissingResultTests(TestCase):
    """Si falta un resultado, soporte lo añade a mano en el panel y la puntuación se recalcula al guardar."""

    def test_admin_inline_result_recalculates(self):
        cache.clear()
        admin = User.objects.create_superuser("admin@example.com", "clave-admin-12345", name="Admin")
        self.client.force_login(admin)
        bird = Pigeon.objects.create(ring="US-25-7000", link_status="verified")
        club = race("Club", "club", 800, 200)
        url = reverse("admin:pigeons_pigeon_change", args=[bird.pk])
        data = {"ring": bird.ring, "ring_raw": "", "name": "", "sex": "", "year": "2025", "country": "US",
                "owner": "", "owner_label": "", "sire": "", "dam": "", "link_status": "verified",
                "manual_adjust": "0", "manual_reason": "",
                "results-TOTAL_FORMS": "1", "results-INITIAL_FORMS": "0", "results-MIN_NUM_FORMS": "0",
                "results-MAX_NUM_FORMS": "1000", "results-0-race": str(club.pk), "results-0-rank": "1"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302, getattr(response, "context", None)
                         and response.context["adminform"].form.errors)
        bird.refresh_from_db()
        self.assertEqual(bird.results.count(), 1)
        self.assertGreater(bird.score, 50)
        self.assertIsNotNone(bird.score_sprint)
        cache.clear()


class ConfigValidationTests(TestCase):
    def test_distance_cuts_must_be_in_order(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            ScoringConfig(middle_from_miles=400, long_from_miles=350).full_clean()
        with self.assertRaises(ValidationError):
            ScoringConfig(field_size_cap=-1).full_clean()
        ScoringConfig().full_clean()
