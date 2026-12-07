from datetime import date

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from pigeons.management.commands.recalcular_puntuaciones import pending_queryset
from pigeons.models import Pigeon, ScoringConfig
from pigeons.scoring import compute_score, get_params, update_score
from races.models import Race, Result
from web import ranking


def set_config(**values):
    config = ScoringConfig.objects.get_or_create(pk=1)[0]
    for key, value in values.items():
        setattr(config, key, value)
    config.save()
    return config


class ScoringConfigTests(TestCase):
    def setUp(self):
        cache.clear()
        self.race = Race.objects.create(name="Final", date=date(2026, 9, 1), country="ZA", tier="final",
                                        field_size=2000, permission="allowed", source_status="imported")
        self.bird = Pigeon.objects.create(ring="ZA-25-0001", link_status="verified")
        Result.objects.create(race=self.race, pigeon=self.bird, rank=1)

    def tearDown(self):
        cache.clear()  # los parámetros quedan en caché: que no pasen a otras pruebas

    def test_defaults_without_config(self):
        self.assertEqual(get_params().weights["parent"], 0.5)

    def test_panel_parameters_change_the_score(self):
        base = compute_score(self.bird).score
        set_config(smoothing_k=10)
        self.assertLess(compute_score(self.bird).score, base)  # más prudencia, menos puntuación

    def test_manual_adjust_is_clamped_and_delta_recorded(self):
        update_score(self.bird)
        self.bird.refresh_from_db()
        first = self.bird.score
        self.assertEqual(round(first, 4), first)  # 4 decimales guardados
        Pigeon.objects.filter(pk=self.bird.pk).update(manual_adjust=25, manual_reason="Error de datos de la fuente")
        update_score(self.bird)
        self.bird.refresh_from_db()
        self.assertAlmostEqual(self.bird.score, min(100, first + 10), places=3)  # máximo ±10 por defecto
        self.assertAlmostEqual(self.bird.score_delta, self.bird.score - first, places=3)

    def test_validation(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            ScoringConfig(yearly_decay=1.5).full_clean()
        with self.assertRaises(ValidationError):
            Pigeon(ring="ZA-25-9", manual_adjust=3).clean()  # sin motivo

    def test_pending_batch_includes_only_birds_with_data(self):
        Pigeon.objects.create(ring="ZA-25-0002")  # sin datos: no hace falta recalcular
        self.assertEqual(list(pending_queryset().values_list("ring", flat=True)), ["ZA-25-0001"])
        call_command("recalcular_puntuaciones", "--pendientes", stdout=open("/dev/null", "w"))
        self.assertFalse(pending_queryset().exists())
        set_config(tier_final=2.0)
        self.assertTrue(pending_queryset().exists())  # cambiar parámetros obliga a recalcular


class RankingTests(TestCase):
    def setUp(self):
        cache.clear()
        mk = Pigeon.objects.create
        self.a = mk(ring="BE-25-0001", name="Alfa", score=97.5021, score_confidence=0.6, score_delta=0.42,
                    country="BE", year=2025, sex="M")
        self.b = mk(ring="BE-25-0002", name="Beta", score=97.5021, score_confidence=0.7, country="BE", year=2025)
        self.c = mk(ring="NL-24-0003", name="Gama", score=80.0, score_confidence=0.3, country="NL", year=2024,
                    score_delta=-1.25)
        self.low = mk(ring="NL-24-0004", score=99.0, score_confidence=0.02)  # pocos datos: fuera
        self.hidden = mk(ring="NL-24-0005", score=99.5, score_confidence=0.9, ranking_hidden=True)

    def tearDown(self):
        cache.clear()

    def test_order_ties_and_exclusions(self):
        rings = list(ranking.ranked().values_list("ring", flat=True))
        self.assertEqual(rings, ["BE-25-0002", "BE-25-0001", "NL-24-0003"])
        self.assertEqual(ranking.position(self.a), 2)
        self.assertIsNone(ranking.position(self.hidden))

    def test_home_shows_ranking_with_two_decimals(self):
        response = self.client.get("/")
        self.assertContains(response, "Ranking de palomas")
        self.assertContains(response, "97,50")
        self.assertContains(response, "▲ 0,42")
        self.assertContains(response, "▼ 1,25")
        self.assertNotContains(response, "NL-24-0005")

    def test_ranking_page_and_filters(self):
        response = self.client.get(reverse("web:ranking"), {"pais": "NL"})
        self.assertEqual([p.ring for p in response.context["result"]["rows"]], ["NL-24-0003"])
        response = self.client.get(reverse("web:ranking"), {"p": "abc"})
        self.assertEqual(response.status_code, 200)

    def test_pigeon_page_shows_position_and_manual_adjust(self):
        Pigeon.objects.filter(pk=self.a.pk).update(manual_adjust=-2, manual_reason="Resultado duplicado en la fuente")
        response = self.client.get(reverse("web:pigeon", args=[self.a.ring]))
        self.assertContains(response, "#2")
        self.assertContains(response, "Resultado duplicado en la fuente")

    def test_faq_explains_with_live_parameters(self):
        response = self.client.get(reverse("web:faq"))
        self.assertContains(response, "¿Cómo se calcula la puntuación?")
        self.assertContains(response, "FAQPage")
        self.assertContains(response, "15 %")  # pérdida anual por defecto
        set_config(yearly_decay=0.8)
        self.assertContains(self.client.get(reverse("web:faq")), "20 %")

    def test_admin_parameters_page(self):
        admin = User.objects.create_superuser("admin@example.com", "clave-admin-12345", name="Admin")
        self.client.force_login(admin)
        response = self.client.get(reverse("admin:pigeons_scoringconfig_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(ScoringConfig.objects.filter(pk=1).exists())
        self.assertEqual(self.client.get(reverse("admin:pigeons_scoringconfig_change", args=[1])).status_code, 200)
