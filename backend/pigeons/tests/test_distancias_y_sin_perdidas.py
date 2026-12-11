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
        self.assertNotContains(self.client.get(reverse("web:pigeon", args=[bird.ring])), "Medio fondo")  # sin cuenta
        self.client.force_login(User.objects.create_user(email="ver@example.com", password="x-clave-larga-123", name="Ver"))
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

    def test_current_ranking_counts_last_three_seasons_only(self):
        from dataclasses import replace

        base = Params.defaults()
        before = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY, base)[(0, "all")]["score"]
        # Hace 3 temporadas (2023): ya no aporta al ranking actual, pero sí al ranking de 2023.
        old_kid = Pigeon.objects.create(ring="US-23-4000", year=2023, sire=self.sire, dam=self.dam,
                                        link_status="verified")
        Result.objects.create(race=race("Final 2023", "final", 5000, 400, day=date(2023, 9, 1)), pigeon=old_kid,
                              rank=1)
        declare(self.sire, self.dam, [old_kid], 2023)
        data = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY, base)
        self.assertAlmostEqual(data[(0, "all")]["score"], before, places=6)
        self.assertEqual(data[(2023, "all")]["children_competed"], 1)
        # Hace 2 temporadas (2024): cuenta, con −10 % por temporada (0,9² = 0,81).
        kid = Pigeon.objects.create(ring="US-24-4001", year=2024, sire=self.sire, dam=self.dam,
                                    link_status="verified")
        Result.objects.create(race=race("Final 2024", "final", 5000, 400, day=date(2024, 9, 1)), pigeon=kid, rank=1)
        declare(self.sire, self.dam, [kid], 2024)
        slow = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY, base)[(0, "all")]
        fast = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY, replace(base, pair_decay=0.5))[(0, "all")]
        self.assertGreater(slow["score"], before)
        self.assertGreater(slow["score"], fast["score"])  # con menos descuento, el ganador de 2024 pesa más
        self.assertEqual(slow["children_competed"], 5)
        from pigeons.scoring import pair_result_weight, result_weight

        full = result_weight("final", 5000, date(2024, 9, 1), date(2024, 9, 1), base)
        self.assertAlmostEqual(pair_result_weight("final", 5000, date(2024, 9, 1), TODAY, base), full * 0.81)
        self.assertEqual(pair_result_weight("final", 5000, date(2023, 9, 1), TODAY, base), 0)

    def test_youngster_lost_in_final_still_counts_its_earlier_races(self):
        from pigeons.scoring import performance

        hotspot = race("Hot spot", "hotspot", 5000, 300, day=date(2026, 8, 1))
        kid = Pigeon.objects.get(ring="US-26-201")  # el que se perdió en la final
        Result.objects.create(race=hotspot, pigeon=kid, rank=300)
        data = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY)[(2026, "all")]  # por año: sin antigüedad
        self.assertEqual((data["children_competed"], data["children_returned"]), (4, 4))
        # Solo ese pichón: media ponderada de hot spot (peso 1) y final perdida (peso 1,5), mismo lote.
        expected = (performance(300, 5000) * 1.0 + 15 * 1.5) / 2.5
        self.assertAlmostEqual(data["breakdown"]["child"]["n"], 4)
        # Una pareja con un solo pichón: dos carreras, perdido en la final.
        sire = Pigeon.objects.create(ring="US-22-5000", sex="M")
        dam = Pigeon.objects.create(ring="US-22-5001", sex="H")
        solo = Pigeon.objects.create(ring="US-26-5002", sire=sire, dam=dam, link_status="verified")
        Result.objects.create(race=hotspot, pigeon=solo, rank=300)
        Result.objects.create(race=Race.objects.get(name="Final"), pigeon=solo, rank=None)
        declare(sire, dam, [solo], 2026)
        solo_data = compute_pair(sire.pk, dam.pk, self.region, TODAY)[(2026, "all")]
        self.assertAlmostEqual(solo_data["breakdown"]["child"]["avg"], round(expected, 2), places=2)
        self.assertEqual(solo_data["children_returned"], 1)  # cuenta en «sin perdidas» con su hot spot
        self.assertGreater(solo_data["score_returned"], solo_data["score"])

    def test_races_under_100_pigeons_do_not_count(self):
        bird = Pigeon.objects.create(ring="US-25-6000", link_status="verified")
        small = race("Club pequeño", "club", 99, 200)
        Result.objects.create(race=small, pigeon=bird, rank=1)
        update_score(bird, today=TODAY)
        bird.refresh_from_db()
        self.assertEqual((bird.score, bird.score_results), (50.0, 0))
        small.field_size = 100
        small.save()
        update_score(bird, today=TODAY)
        bird.refresh_from_db()
        self.assertGreater(bird.score, 50)

    def test_pair_page_and_faq(self):
        page = self.client.get(reverse("web:pair", args=[self.sire.ring, self.dam.ring]))
        self.assertContains(page, "Sin perdidas")
        self.assertContains(page, "3 sin perderse")
        faq = self.client.get(reverse("web:faq"))
        for text in ("Velocidad", "Medio fondo", "Fondo", "350 millas o más", "log10(palomas)",
                     "Sin perdidas.", "al menos 2 pichones", "Falta un resultado de mi paloma",
                     "contact@", "10 %", "menos de 100 palomas", "últimas 3 temporadas", "49,86",
                     "(80 + 72) ÷ 2 = 76"):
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
                "ring_aliases-TOTAL_FORMS": "0", "ring_aliases-INITIAL_FORMS": "0",
                "ring_aliases-MIN_NUM_FORMS": "0", "ring_aliases-MAX_NUM_FORMS": "1000",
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
