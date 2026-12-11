from datetime import date

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from pigeons.management.commands.recalcular_puntuaciones import pending_queryset
from pigeons.models import PairScore, Pigeon, ScoringConfig
from pigeons.scoring import compute_score, get_params, update_score
from races.models import Race, Result
from web import ranking

from .declare import declare, us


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


class PairRankingTests(TestCase):
    """Ranking de parejas reproductoras: todos los parientes declarados a tiempo, por años, mínimos y ajustes."""

    def setUp(self):
        cache.clear()
        mk = Pigeon.objects.create
        self.final = Race.objects.create(name="Final", date=date(2026, 9, 1), country="ZA", tier="final",
                                         field_size=2000, permission="allowed", source_status="imported")
        self.club = Race.objects.create(name="Club", date=date(2026, 5, 1), country="BE", tier="club",
                                        field_size=200, permission="allowed", source_status="imported")
        self.old = Race.objects.create(name="Final 2024", date=date(2024, 9, 1), country="ZA", tier="final",
                                       field_size=2000, permission="allowed", source_status="imported")
        hidden_race = Race.objects.create(name="Sin permiso", date=date(2026, 5, 1), country="BE", field_size=100,
                                          permission="not_allowed")
        # Pareja A: 3 hijos que ganan en 2026 y un nieto.
        self.a_sire, self.a_dam = mk(ring="BE-20-0001", sex="M", name="Storm"), mk(ring="BE-20-0002", sex="H")
        self.kids = [mk(ring=f"BE-25-00{i}", year=2025, sire=self.a_sire, dam=self.a_dam, link_status="verified")
                     for i in range(10, 13)]
        for rank, kid in zip((1, 2, 3), self.kids):
            Result.objects.create(race=self.final, pigeon=kid, rank=rank)
        Result.objects.create(race=hidden_race, pigeon=self.kids[0], rank=100)  # fuente no permitida: no cuenta
        hen = mk(ring="BE-24-0300", sex="H")
        grand = mk(ring="BE-26-0099", year=2026, sire=self.kids[0], dam=hen, link_status="verified")
        Result.objects.create(race=self.club, pigeon=grand, rank=150)
        declare(self.a_sire, self.a_dam, self.kids, 2025)
        declare(self.kids[0], hen, [grand], 2026)
        # Pareja B: un solo pariente con resultado (no llega al mínimo de 2).
        self.b_sire, self.b_dam = mk(ring="NL-20-0001", sex="M", country="NL"), mk(ring="NL-20-0002", sex="H")
        lucky = mk(ring="NL-24-0005", year=2024, sire=self.b_sire, dam=self.b_dam, link_status="verified")
        Result.objects.create(race=self.final, pigeon=lucky, rank=1)
        declare(self.b_sire, self.b_dam, [lucky], 2024)
        # Pareja C: 2 hijos con resultados medios en 2024.
        self.c_sire, self.c_dam = mk(ring="NL-20-0003", sex="M", country="NL"), mk(ring="NL-20-0004", sex="H")
        c_kids = []
        for i, rank in enumerate((900, 1100)):
            kid = mk(ring=f"NL-23-010{i}", year=2023, sire=self.c_sire, dam=self.c_dam, link_status="pending")
            Result.objects.create(race=self.old, pigeon=kid, rank=rank)
            c_kids.append(kid)
        declare(self.c_sire, self.c_dam, c_kids, 2023)
        self.region = us()
        call_command("recalcular_parejas", "--todas", stdout=open("/dev/null", "w"))

    def tearDown(self):
        cache.clear()

    def row(self, sire, dam, year=0, age="all"):
        return PairScore.objects.get(sire=sire, dam=dam, region=self.region, year=year, age=age)

    def ranked(self, year=0, **kwargs):
        return ranking.ranked(self.region, year, listing=ranking.OPEN, **kwargs)

    def test_pair_score_from_children_and_grandchildren(self):
        a = self.row(self.a_sire, self.a_dam)
        self.assertEqual((a.competitors, a.results, a.children), (4, 4, 3))
        self.assertGreater(a.score, 65)
        self.assertEqual(round(a.score, 4), a.score)
        self.assertEqual(a.breakdown["child"]["n"], 3)
        self.assertEqual(a.breakdown["grandchild"]["n"], 1)
        self.assertGreater(a.breakdown["child"]["w"], a.breakdown["grandchild"]["w"] * 3)  # los hijos pesan más
        self.assertEqual(self.row(self.a_sire, self.a_dam, 2026).competitors, 4)  # por año de las carreras
        self.assertFalse(PairScore.objects.filter(sire=self.a_sire, year=2025).exists())

    def test_kinship_table_covers_the_whole_family(self):
        from pigeons.pairs import pair_members

        mk = Pigeon.objects.create
        gp_s, gp_d = mk(ring="DE-15-0001", sex="M"), mk(ring="DE-15-0002", sex="H")
        sire = mk(ring="DE-20-0001", sex="M", sire=gp_s, dam=gp_d, link_status="verified")
        brother = mk(ring="DE-20-0002", sex="M", sire=gp_s, dam=gp_d, link_status="verified")
        half = mk(ring="DE-20-0003", sex="M", sire=gp_s, link_status="verified")
        nephew_dam = mk(ring="DE-21-0005", sex="H")
        nephew = mk(ring="DE-23-0004", sire=brother, dam=nephew_dam, link_status="verified")
        dam = mk(ring="DE-20-0010", sex="H", link_status="verified")
        other_hen = mk(ring="DE-20-0011", sex="H")
        child = mk(ring="DE-24-0020", sire=sire, dam=dam, link_status="verified")
        half_child = mk(ring="DE-24-0021", sire=sire, dam=other_hen, link_status="verified")
        unproven = mk(ring="DE-24-0022", sire=sire, dam=dam, link_status="pending")
        members = pair_members(sire, dam, get_params())
        expected = {child.pk: ("child", 1.0), half_child.pk: ("half_child", 0.5), brother.pk: ("sibling", 0.5),
                    gp_s.pk: ("parent", 0.5), sire.pk: ("self", 0.5), dam.pk: ("self", 0.5),
                    half.pk: ("half_sibling", 0.25), nephew.pk: ("nephew", 0.25), unproven.pk: ("child", 0.5)}
        for pk, value in expected.items():
            self.assertEqual(members[pk], value, pk)
        # Los resultados de un hermano y de un sobrino también mueven la puntuación de la pareja.
        declare(sire, dam, [child], 2024)
        declare(gp_s, gp_d, [brother], 2020)
        declare(brother, nephew_dam, [nephew], 2023)
        Result.objects.create(race=self.final, pigeon=brother, rank=1)
        Result.objects.create(race=self.final, pigeon=nephew, rank=5)
        from pigeons.pairs import refresh_pairs_of

        refresh_pairs_of([brother.pk, nephew.pk])
        row = self.row(sire, dam)
        self.assertEqual((row.competitors, set(row.breakdown)), (2, {"sibling", "nephew"}))
        self.assertGreater(row.score, 55)

    def test_relative_with_many_results_weighs_more_than_a_single_lucky_one(self):
        from pigeons.pairs import compute_pair

        one = compute_pair(self.a_sire.pk, self.a_dam.pk, self.region)[(0, "all")]["breakdown"]["child"]["w"]
        for _ in range(4):
            race = Race.objects.create(name="Otra", date=date(2026, 8, 1), country="ZA", tier="final",
                                       field_size=2000, permission="allowed", source_status="imported")
            for kid in self.kids:
                Result.objects.create(race=race, pigeon=kid, rank=10)
        many = compute_pair(self.a_sire.pk, self.a_dam.pk, self.region)[(0, "all")]["breakdown"]["child"]["w"]
        self.assertGreater(many, one)
        set_config(pair_result_k=0)
        self.assertAlmostEqual(
            compute_pair(self.a_sire.pk, self.a_dam.pk, self.region)[(0, "all")]["breakdown"]["child"]["w"], 3.0)

    def test_ranking_order_minimum_and_years(self):
        rows = list(self.ranked())
        self.assertEqual([(r.sire_id, r.dam_id) for r in rows], [(self.a_sire.pk, self.a_dam.pk),
                                                                 (self.c_sire.pk, self.c_dam.pk)])
        self.assertEqual([r.sire_id for r in self.ranked(2024)], [self.c_sire.pk])
        self.assertEqual([r.sire_id for r in self.ranked(2026)], [self.a_sire.pk])
        self.assertEqual(list(ranking.ranked(self.region)), [])  # sin series de anillas, nadie en el principal
        set_config(pair_min_children=1)
        self.assertEqual(len(list(self.ranked())), 4)  # B y la pareja del nieto, con un pichón cada una

    def test_new_result_updates_pair_right_away(self):
        before = self.row(self.c_sire, self.c_dam).score
        kid = Pigeon.objects.filter(sire=self.c_sire).first()
        Result.objects.create(race=self.club, pigeon=kid, rank=1)
        from pigeons.scoring import refresh_family

        refresh_family(kid)
        after = self.row(self.c_sire, self.c_dam)
        self.assertGreater(after.score, before)
        self.assertAlmostEqual(after.score_delta, after.score - before, places=3)
        self.assertFalse(after.stale)

    def test_parameter_change_marks_pairs_pending(self):
        from pigeons.management.commands.recalcular_parejas import pending_pairs

        self.assertEqual(pending_pairs(), [])
        PairScore.objects.update(stale=True)
        self.assertEqual(len(pending_pairs()), 4)  # A, B, C y la del nieto
        call_command("recalcular_parejas", stdout=open("/dev/null", "w"))
        self.assertEqual(pending_pairs(), [])

    def test_manual_adjust_and_hidden_survive_recalculation(self):
        a = self.row(self.a_sire, self.a_dam)
        base = a.score
        a.manual_adjust, a.manual_reason, a.ranking_hidden = -3, "Resultado duplicado", True
        a.save()
        from pigeons.pairs import save_pair

        save_pair(self.a_sire.pk, self.a_dam.pk)
        a.refresh_from_db()
        self.assertAlmostEqual(a.score, base - 3, places=3)
        self.assertTrue(a.ranking_hidden)
        self.assertNotIn(a.pk, [r.pk for r in self.ranked()])

    def test_home_ranking_and_pages(self):
        response = self.client.get("/")
        self.assertContains(response, "Ranking de parejas reproductoras")
        self.assertContains(response, "Storm")
        self.assertNotContains(response, "NL-20-0001")
        self.assertContains(response, "Ver 100 más")
        response = self.client.get(reverse("web:ranking"), {"anio": "2024", "lista": "abierto"})
        self.assertEqual(len(response.context["result"]["rows"]), 1)
        response = self.client.get(reverse("web:ranking"), {"pais": "NL", "p": "x"})
        self.assertEqual(response.status_code, 200)
        page = self.client.get(reverse("web:pair", args=[self.a_sire.ring, self.a_dam.ring]))
        self.assertContains(page, "#1")
        self.assertContains(page, "BE-25-0010")
        self.assertContains(page, "Hijos de la pareja")
        self.assertEqual(self.client.get(reverse("web:pair", args=["XX-00-1", "XX-00-2"])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("web:pigeon", args=[self.a_sire.ring])), "Como reproductora")
        self.client.force_login(User.objects.create_user(email="ver@example.com", password="x-clave-larga-123", name="Ver"))
        self.assertContains(self.client.get(reverse("web:pigeon", args=[self.a_sire.ring])), "Como reproductora")

    def test_hundred_per_page(self):
        self.assertEqual(ranking.PAGE_SIZE, 100)
        sire = Pigeon.objects.create(ring="DE-20-5000", sex="M")
        for i in range(110):
            dam = Pigeon.objects.create(ring=f"DE-20-6{i:03d}", sex="H")
            PairScore.objects.create(sire=sire, dam=dam, region=self.region, year=0, score=60 + i / 1000,
                                     competitors=5, children_competed=5, stale=False)
        first = ranking.page(self.ranked(), 1)
        self.assertEqual((len(first["rows"]), first["has_next"]), (100, True))
        second = ranking.page(self.ranked(), 2)
        self.assertEqual(second["rows"][0].position, 101)

    def test_faq_explains_pairs_with_live_parameters(self):
        response = self.client.get(reverse("web:faq"))
        self.assertContains(response, "¿Cómo se calcula el ranking de parejas reproductoras?")
        self.assertContains(response, "Hermanos del macho o de la hembra")
        self.assertContains(response, "FAQPage")
        self.assertContains(response, "15 %")
        set_config(yearly_decay=0.8, pair_min_children=4, pair_w_cousin=0.111)
        response = self.client.get(reverse("web:faq"))
        self.assertContains(response, "20 %")
        self.assertContains(response, "al menos 4 pichones")
        self.assertContains(response, "0,111")

    def test_admin_pages(self):
        admin = User.objects.create_superuser("admin@example.com", "clave-admin-12345", name="Admin")
        self.client.force_login(admin)
        page = self.client.get(reverse("admin:pigeons_scoringconfig_change", args=[1]))
        self.assertContains(page, "tabla de parentesco")
        self.assertContains(page, "pair_w_nephew")
        self.assertEqual(self.client.get(reverse("admin:pigeons_pairscore_changelist"), {"q": "be200001"}).status_code, 200)
        a = self.row(self.a_sire, self.a_dam)
        self.assertEqual(self.client.get(reverse("admin:pigeons_pairscore_change", args=[a.pk])).status_code, 200)
