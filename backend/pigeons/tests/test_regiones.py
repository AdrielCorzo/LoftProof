"""Ranking por región: declarar antes de volar, adultas, perdidas marcadas, palomar completo y fechas."""
from datetime import date
from unittest import mock

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from loft import services
from loft.models import LoftBird, Season, SeasonBird
from pigeons.models import PairScore, Pigeon, Region
from pigeons.pairs import compute_pair, declared_in, save_pair
from races.models import Race, Result
from web import ranking

from .declare import breeder, declare, moment, us

TODAY = date(2026, 12, 7)


def race(name, day, tier="final", field=1000):
    return Race.objects.create(name=name, date=day, country="US", tier=tier, field_size=field,
                               permission="allowed", source_status="imported")


class RegionDatesTests(TestCase):
    def test_united_states_dates(self):
        region = us()
        self.assertTrue(region.active)
        self.assertEqual(region.deadline(2027), date(2027, 8, 1))
        self.assertEqual(region.breeding(2027), (date(2026, 12, 1), date(2027, 5, 31)))
        self.assertEqual(region.young_season(2027), (date(2027, 8, 1), date(2027, 12, 31)))
        self.assertEqual(region.open_season(TODAY), 2027)
        self.assertEqual(region.open_season(date(2027, 7, 31)), 2027)
        self.assertEqual(region.open_season(date(2027, 8, 1)), 2028)

    def test_southern_hemisphere_flies_the_next_year(self):
        south = Region.objects.create(code="sur", name_es="Sur", name_en="South", breeding_start_month=7,
                                      breeding_start_offset=0, breeding_end_month=10, young_start_month=5,
                                      young_start_offset=1, young_end_month=10, young_end_day=31)
        self.assertEqual(south.deadline(2026), date(2027, 5, 1))
        self.assertEqual(south.young_season(2026), (date(2027, 5, 1), date(2027, 10, 31)))
        cuba = Region(code="cu", young_start_month=9, young_end_month=3, young_end_day=31)
        self.assertEqual(cuba.young_season(2026), (date(2026, 9, 1), date(2027, 3, 31)))  # termina al año siguiente

    def test_validation(self):
        with self.assertRaises(ValidationError):
            Region(code="x", name_es="X", name_en="X", young_start_month=2, young_start_day=30).full_clean()
        with self.assertRaises(ValidationError):
            Region(code="x", name_es="X", name_en="X", young_start_offset=2).full_clean()


class DeclareBeforeFlyingTests(TestCase):
    def setUp(self):
        cache.clear()
        mk = Pigeon.objects.create
        self.region = us()
        self.sire, self.dam = mk(ring="US-22-1", sex="M"), mk(ring="US-22-2", sex="H")
        self.kids = [mk(ring=f"US-26-10{i}", year=2026, sire=self.sire, dam=self.dam, link_status="verified")
                     for i in range(4)]
        self.final = race("Final", date(2026, 10, 10), field=2000)
        for rank, kid in zip((1, 2, 1500, 1800), self.kids):
            Result.objects.create(race=self.final, pigeon=kid, rank=rank)

    def tearDown(self):
        cache.clear()

    def head(self):
        return PairScore.objects.get(sire=self.sire, dam=self.dam, region=self.region, year=0, age="all")

    def test_only_youngsters_declared_before_the_season_count(self):
        # Los dos buenos se declararon en octubre (después del 1 de agosto); los dos malos, en marzo.
        declare(self.sire, self.dam, self.kids[2:], 2026)
        declare(self.sire, self.dam, self.kids[:2], 2026, on=date(2026, 10, 20))
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        row = self.head()
        self.assertEqual((row.children_declared, row.children_competed), (2, 2))
        self.assertLess(row.score, 50)  # solo cuentan los malos: declarar a última hora no sirve
        self.assertEqual(set(declared_in(self.region, [k.pk for k in self.kids])), {self.kids[2].pk, self.kids[3].pk})

    def test_waiting_for_results_to_declare_leaves_the_pair_out(self):
        declare(self.sire, self.dam, self.kids, 2026)
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        self.assertEqual((self.head().children_declared, self.head().children_competed), (4, 4))
        # Si el criador espera a ver los resultados para declarar, ninguno cuenta y la pareja no entra.
        SeasonBird.objects.filter(pigeon__in=self.kids).update(declared_at=moment(date(2026, 11, 1)))
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        self.assertEqual((self.head().children_declared, self.head().children_competed), (0, 0))
        self.assertNotIn(self.head().pk, [r.pk for r in ranking.ranked(self.region, listing=ranking.OPEN)])

    def test_races_before_the_declaration_do_not_count(self):
        early = race("Club de julio", date(2026, 7, 5), tier="club", field=300)
        Result.objects.create(race=early, pigeon=self.kids[3], rank=1)
        declare(self.sire, self.dam, self.kids, 2026, on=date(2026, 7, 20))
        data = compute_pair(self.sire.pk, self.dam.pk, self.region, TODAY)[(0, "all")]
        self.assertEqual(data["results"], 4)  # la carrera del 5 de julio no cuenta

    def test_adults_count_only_if_declared_as_youngsters(self):
        declare(self.sire, self.dam, self.kids[:2], 2026)
        old_race = race("Adultas 2027", date(2027, 5, 1), tier="club", field=500)
        for kid in self.kids:
            Result.objects.create(race=old_race, pigeon=kid, rank=10)
        # Los otros dos se apuntan como pichones de 2026 en 2027: tarde, no cuentan nunca.
        declare(self.sire, self.dam, self.kids[2:], 2026, on=date(2027, 1, 10))
        save_pair(self.sire.pk, self.dam.pk, date(2027, 6, 1))
        young = PairScore.objects.get(sire=self.sire, region=self.region, year=0, age="young")
        old = PairScore.objects.get(sire=self.sire, region=self.region, year=0, age="old")
        self.assertEqual((young.children_competed, young.results), (2, 2))
        self.assertEqual((old.children_competed, old.results), (2, 2))
        self.assertEqual(self.head().results, 4)
        page = self.client.get(reverse("web:ranking"), {"edad": "adultas", "lista": "abierto"})
        self.assertEqual([r.pk for r in page.context["result"]["rows"]], [old.pk])

    def test_youngster_marked_lost_without_results_counts_as_lost(self):
        extra = Pigeon.objects.create(ring="US-26-199", year=2026, sire=self.sire, dam=self.dam,
                                      link_status="verified")
        declare(self.sire, self.dam, [*self.kids, extra], 2026)
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        before = self.head()
        LoftBird.objects.create(user=breeder(), pigeon=extra, status=LoftBird.Status.LOST)
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        after = self.head()
        self.assertEqual(after.children_competed, before.children_competed + 1)
        self.assertLess(after.score, before.score)
        self.assertAlmostEqual(after.score_returned, before.score_returned, places=3)  # «sin perdidas» igual
        # Otra cuenta no puede marcar como perdido un pichón que no declaró.
        LoftBird.objects.filter(pigeon=extra).update(user=User.objects.create_user("otro@example.com", "x" * 12))
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        self.assertEqual(self.head().children_competed, before.children_competed)

    def test_parents_must_match(self):
        other = Pigeon.objects.create(ring="US-22-9", sex="H")
        declare(self.sire, other, self.kids, 2026)  # la pareja declarada no son los padres registrados
        save_pair(self.sire.pk, other.pk, TODAY)
        row = PairScore.objects.get(sire=self.sire, dam=other, region=self.region, year=0, age="all")
        self.assertEqual((row.children_declared, row.competitors), (0, 0))

    def test_pair_in_another_region_competes_there(self):
        europe = Region.objects.create(code="eu", name_es="Europa", name_en="Europe", active=True, position=2)
        declare(self.sire, self.dam, self.kids, 2026, region=europe)
        save_pair(self.sire.pk, self.dam.pk, TODAY)
        self.assertFalse(PairScore.objects.filter(sire=self.sire, region=self.region).exists())
        self.assertTrue(PairScore.objects.filter(sire=self.sire, region=europe, children_competed=4).exists())
        cache.clear()
        page = self.client.get(reverse("web:ranking"), {"region": "eu", "lista": "abierto"})
        self.assertEqual(len(page.context["result"]["rows"]), 1)
        page = self.client.get(reverse("web:ranking"), {"region": "us", "lista": "abierto"})
        self.assertEqual(page.context["result"]["rows"], [])


class CompleteLoftTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = breeder()
        self.season = Season.objects.create(user=self.user, year=TODAY.year + 1)
        self.pair, _ = services.add_pair(self.season, 1, "AU 2020 ARPU 1", "AU 2020 ARPU 2")

    def tearDown(self):
        cache.clear()

    def test_series_coverage_and_badge(self):
        y = str(self.season.year)
        services.add_ring_series(self.season, f"AU {y} ARPU", 1, 10)
        self.season.refresh_from_db()
        self.assertEqual((self.season.ring_total, self.season.ring_declared, self.season.ring_coverage), (10, 0, 0.0))
        for n in range(1, 10):  # 9 de 10, escritas de varias formas (con o sin ceros a la izquierda)
            ring = f"AU-{y[2:]}-ARPU-{n:03d}" if n % 2 else f"AU {y} ARPU {n}"
            services.add_youngster(self.pair, ring)
        self.season.refresh_from_db()
        self.assertEqual(self.season.ring_declared, 9)
        self.assertTrue(self.season.is_complete(0.90))
        self.assertFalse(self.season.is_complete(0.95))

    def test_series_rules(self):
        with self.assertRaises(services.LoftError):
            services.add_ring_series(self.season, "AU 2027 ARPU", 10, 5)
        with self.assertRaises(services.LoftError):
            services.add_ring_series(self.season, "AU 2027 ARPU", 1, 5000)
        services.add_ring_series(self.season, "AU 2027 ARPU", 1, 100)
        with self.assertRaises(services.LoftError):
            services.add_ring_series(self.season, "AU-27-ARPU", 50, 150)  # se cruza con la anterior
        services.add_ring_series(self.season, "AU 2027 ARPU", 101, 150)

    def test_complete_flag_reaches_the_main_ranking(self):
        y = self.season.year
        kids = []
        for n in (1, 2):
            entry, _ = services.add_youngster(self.pair, f"AU {y} ARPU {n}")
            kids.append(entry.pigeon)
        final = race("Final", date(y, 10, 1), field=2000)
        for rank, kid in zip((1, 2), kids):
            Result.objects.create(race=final, pigeon=kid, rank=rank)
        save_pair(self.pair.sire_id, self.pair.dam_id, date(y, 12, 1))
        row = PairScore.objects.get(sire=self.pair.sire, year=0, age="all")
        self.assertFalse(row.complete)
        self.assertEqual(list(ranking.ranked(us())), [])
        services.add_ring_series(self.season, f"AU {y} ARPU", 1, 2)
        save_pair(self.pair.sire_id, self.pair.dam_id, date(y, 12, 1))
        row.refresh_from_db()
        self.assertTrue(row.complete)
        self.assertEqual(row.seasons, 1)
        self.assertEqual([r.pk for r in ranking.ranked(us())], [row.pk])
        self.assertEqual(ranking.position(row), 1)


class PanelTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = breeder()
        self.client.force_login(self.user)

    def tearDown(self):
        cache.clear()

    @mock.patch("loft.deadlines.timezone.localdate", return_value=TODAY)
    def test_dashboard_shows_countdown(self, _today):
        page = self.client.get(reverse("web:dashboard"))
        self.assertContains(page, "Estados Unidos · pichones 2027")
        self.assertContains(page, "Faltan 237 días")
        self.assertContains(page, "data-countdown=\"2027-08-01T00:00:00")
        self.assertContains(page, "Vuelos de adultas")

    @mock.patch("loft.deadlines.timezone.localdate", return_value=TODAY)
    def test_closed_season_marks_late_youngsters(self, _today):
        season = Season.objects.create(user=self.user, year=2026)
        pair, _ = services.add_pair(season, 1, "US-24-1", "US-24-2")
        entry, _ = services.add_youngster(pair, "US-26-5")
        page = self.client.get(reverse("web:season", args=[2026]))
        self.assertContains(page, "cerró el")
        self.assertContains(page, "US-26-5 *")
        self.assertContains(page, "Estados Unidos")
        self.assertContains(page, "Anillas compradas y palomar completo")

    def test_add_series_from_the_panel(self):
        Season.objects.create(user=self.user, year=2027)
        response = self.client.post(reverse("web:season_add_series", args=[2027]),
                                    {"prefix": "AU 2027 ARPU", "first": "1", "last": "50", "attest": "on"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Season.objects.get(user=self.user, year=2027).ring_total, 50)
        series = Season.objects.get(user=self.user, year=2027).ring_series.get()
        other = User.objects.create_user("otro@example.com", "clave-otro-12345", email_verified=True)
        self.client.force_login(other)
        Season.objects.create(user=other, year=2027)
        response = self.client.post(reverse("web:season_remove_series", args=[2027, series.pk]))
        self.assertEqual(response.status_code, 404)  # nadie borra series de otra cuenta

    def test_pair_needs_an_available_region(self):
        season = Season.objects.create(user=self.user, year=2027)
        Region.objects.update(active=False)
        cache.clear()
        with self.assertRaises(services.LoftError):
            services.add_pair(season, 1, "US-24-1", "US-24-2")

    def test_moving_a_youngster_is_a_new_declaration(self):
        season = Season.objects.create(user=self.user, year=2027)
        a, _ = services.add_pair(season, 1, "US-24-1", "US-24-2")
        b, _ = services.add_pair(season, 2, "US-24-3", "US-24-4")
        entry, _ = services.add_youngster(a, "US-27-9")
        SeasonBird.objects.filter(pk=entry.pk).update(declared_at=moment(date(2025, 1, 1)))
        entry = services._put_in_season(season, entry.pigeon, SeasonBird.Category.YOUNG, pair=b)
        self.assertEqual(entry.pair, b)
        self.assertGreater(entry.declared_at, moment(date(2025, 1, 1)))
        same = services._put_in_season(season, entry.pigeon, SeasonBird.Category.YOUNG, pair=b)
        self.assertEqual(same.declared_at, entry.declared_at)  # volver a guardarlo en la misma pareja no cambia la fecha


class CoherenceAdminTests(TestCase):
    def test_coherence_page_lists_signals(self):
        cache.clear()
        mk = Pigeon.objects.create
        sire, dam = mk(ring="US-22-1", sex="M"), mk(ring="US-22-2", sex="H")
        kid = mk(ring="US-25-7", year=2025, sire=sire, dam=dam)
        Result.objects.create(race=race("Final", date(2025, 9, 1)), pigeon=kid, rank=1)
        declare(sire, dam, [kid], 2025, on=date(2025, 10, 1))  # declarado después de correr
        stray = mk(ring="US-24-8", year=2024, sire=sire, dam=dam)
        declare(sire, dam, [stray], 2025)  # anilla de otro año
        admin = User.objects.create_superuser("admin@example.com", "clave-admin-12345", name="Admin")
        self.client.force_login(admin)
        page = self.client.get(reverse("admin:loft_coherencereview_changelist"))
        self.assertContains(page, "Pichones declarados después de su primera carrera · 1")
        self.assertContains(page, "Pichones con anilla de otro año · 1")
        self.assertContains(page, "US-25-7")
        self.assertEqual(self.client.get(reverse("admin:pigeons_region_changelist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:pigeons_region_change", args=[us().pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:loft_ringseries_changelist")).status_code, 200)
        cache.clear()


class FaqAndPoliciesTests(TestCase):
    def tearDown(self):
        from django.utils import translation

        translation.activate("es")  # las páginas /en/ dejan el inglés activo en el hilo de las pruebas
        cache.clear()

    def test_faq_explains_regions_deadlines_and_complete_loft(self):
        cache.clear()
        page = self.client.get(reverse("web:faq"))
        for text in ("¿Qué tengo que declarar y hasta cuándo?", "Estados Unidos", "Hay una región por país",
                     reverse("web:regions"), "fecha provisional",
                     "¿Qué es el ranking principal y el palomar completo?", "al menos el 90 %",
                     "¿Qué pasa con los pichones que se pierden?", "Ningún criador sube resultados"):
            self.assertContains(page, text)
        page = self.client.get("/en" + reverse("web:faq"))
        self.assertContains(page, "What do I have to declare, and by when?")
        self.assertContains(page, "/en/regiones/")

    def test_english_ranking_page(self):
        cache.clear()
        page = self.client.get("/en" + reverse("web:ranking"))
        self.assertContains(page, "United States")
        self.assertContains(page, "No pairs from complete lofts with enough data yet.")

    def test_policies_mention_regions(self):
        from pathlib import Path

        from django.conf import settings

        folder = Path(settings.LEGAL_DOCS_DIR)
        sources = (folder / "fuentes-de-datos.es.md").read_text(encoding="utf-8")
        self.assertIn("antes del primer día de la temporada de pichones", sources)
        self.assertIn("palomar completo", sources)
        self.assertIn("before the first day of that region's young bird season",
                      (folder / "data-sources.en.md").read_text(encoding="utf-8"))
        self.assertIn("región donde vuelan sus pichones", (folder / "terminos.es.md").read_text(encoding="utf-8"))
