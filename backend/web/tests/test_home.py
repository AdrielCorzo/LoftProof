"""Portada: beneficios, «Cómo funciona» plegado, ranking de parejas por zona y mejores pichones."""
import datetime

from django.core.cache import cache
from django.test import TestCase
from django.utils import translation

from pigeons.models import PairScore, Pigeon, Region
from races.models import Race, Result
from web import home


class HomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def bird(ring, country, sex, year=2025, score=60.0, **kw):
            kw.setdefault("scored", True)
            return Pigeon.objects.create(ring=ring, country=country, sex=sex, year=year, score=score, **kw)

        cls.be_m, cls.be_h = bird("BE-24-1", "BE", "M"), bird("BE-24-2", "BE", "H")
        cls.cu_m, cls.cu_h = bird("CU-24-1", "CU", "M"), bird("CU-24-2", "CU", "H")
        us = Region.objects.get(code="us")
        PairScore.objects.create(sire=cls.be_m, dam=cls.be_h, region=us, score=91.5, children_competed=3, complete=True)
        PairScore.objects.create(sire=cls.cu_m, dam=cls.cu_h, region=us, score=88.25, children_competed=2,
                                 complete=True)
        race = Race.objects.create(name="Derby", date=datetime.date(2026, 10, 1), country="ZA", field_size=500)
        cls.young_top = bird("ZA-26-10", "ZA", "M", year=2026, score=95.0, name="Relámpago")
        cls.young_low = bird("ZA-26-11", "ZA", "H", year=2026, score=70.0)
        cls.young_hidden = bird("ZA-26-12", "ZA", "H", year=2026, score=99.0, ranking_hidden=True)
        cls.old = bird("ZA-25-13", "ZA", "M", year=2025, score=99.5)
        cls.no_results = bird("ZA-26-14", "ZA", "M", year=2026, score=99.9)
        for p in (cls.young_top, cls.young_low, cls.young_hidden, cls.old):
            Result.objects.create(race=race, pigeon=p, rank=1)

    def setUp(self):
        cache.clear()
        translation.activate("es")
        self.addCleanup(translation.activate, "es")

    def test_home_shows_benefits_and_folded_how_it_works(self):
        page = self.client.get("/")
        self.assertContains(page, "Pedigrí de palomas mensajeras y palomar digital")
        self.assertContains(page, "Tus años anteriores con una foto.")
        self.assertContains(page, '<details class="how">')  # plegado: se abre con un clic
        self.assertContains(page, "¿Cómo se verifica el pedigrí de una paloma?")
        self.assertContains(page, "5 créditos de regalo")
        self.assertContains(page, "×0,5")  # pesos reales del panel en la gráfica

    def test_zone_tabs_link_to_filtered_ranking(self):
        page = self.client.get("/")
        self.assertContains(page, 'for="z1"')
        self.assertContains(page, "/ranking/?pais=BE")
        self.assertContains(page, "/ranking/?pais=CU")

    def test_youngsters_last_season_with_own_results_only(self):
        season, rows = home.youngsters()
        self.assertEqual(season, 2026)
        self.assertEqual([p.ring for p in rows], ["ZA-26-10", "ZA-26-11"])  # sin ocultas, sin las de 2025 ni sin resultados
        self.assertContains(self.client.get("/"), "Mejores pichones de 2026")

    def test_stats_hidden_until_enough_pigeons(self):
        self.assertIsNone(home.stats())
        self.assertNotContains(self.client.get("/"), 'class="stats"')

    def test_single_zone_shows_no_tabs(self):
        PairScore.objects.filter(sire=self.cu_m).delete()
        self.assertEqual(home.zones(), [])
        self.assertNotContains(self.client.get("/"), 'for="z1"')

    def test_english(self):
        page = self.client.get("/en/")
        self.assertContains(page, "Racing pigeon pedigrees and digital loft")
        self.assertContains(page, "pedigree verified?</h2>")
        self.assertContains(page, "Top young birds of 2026")

    def test_role_picker_has_three_views(self):
        page = self.client.get("/")
        self.assertContains(page, 'name="soy" id="r', count=3)
        for value in ("palomero", "one-loft", "club"):
            self.assertContains(page, 'value="%s"' % value)
        self.assertContains(page, "Dueño de one loft")
        self.assertContains(page, "Organizador de club")
        self.assertContains(page, "Tu derby one loft en el directorio de LoftProof")
        self.assertContains(page, "Tu club en el directorio de LoftProof")
        self.assertContains(page, "<h1>", count=1)  # el H1 de SEO sigue siendo el del palomero
        self.assertContains(page, 'value="palomero" checked')
        # Sin ficha propia: el organizador escribe para que la armemos.
        self.assertContains(page, "Añadir mi one loft")
        self.assertContains(page, "Añadir mi club")

    def test_organizer_goes_straight_to_edit_own_listing(self):
        from accounts.models import User
        from directory.models import Listing

        user = User.objects.create_user(email="org@example.com", password="x-clave-larga-123", name="Org")
        Listing.objects.create(kind=Listing.Kind.ONE_LOFT, name="Derby Sol", slug="derby-sol", country="US",
                               season=2027, account=user)
        self.client.force_login(user)
        page = self.client.get("/")
        self.assertContains(page, 'href="/cuenta/directorio/derby-sol/">Editar mi ficha')
        self.assertNotContains(page, "Añadir mi one loft")
        self.assertContains(page, "Añadir mi club")
