"""Página «Emparejar»: qué enseña, con qué palomas funciona y quién puede usarla."""
from datetime import timedelta

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation

from accounts.models import User
from credits.models import PigeonAccess
from legal.models import PolicyVersion
from legal.services import accept
from loft import services
from loft.models import LoftBird, Pair
from pigeons.models import Pigeon, Region

PASSWORD = "paloma-mensajera-77"
VERIFIED = Pigeon.LinkStatus.VERIFIED


@override_settings(EMAIL_VERIFICATION_REQUIRED=False)
class PairingTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.ana = User.objects.create_user("ana@example.com", PASSWORD, name="Ana", loft_name="Loft Ana")
        self.eve = User.objects.create_user("eve@example.com", PASSWORD, name="Eve", loft_name="Loft Eve")
        for user in (self.ana, self.eve):
            for kind in PolicyVersion.Kind.values:
                accept(user, PolicyVersion.current(kind))
        # Abuelos sin dueño; el macho y sus dos candidatas son de Ana.
        self.abuelo = self.bird("BE-18-1000001", "M", name="Viejo")
        self.abuela = self.bird("BE-18-1000002", "H")
        self.otra = self.bird("BE-18-1000003", "H")
        self.macho = self.bird("BE-21-2000001", "M", self.abuelo, self.abuela, owner=self.ana, name="Rayo")
        self.media = self.bird("BE-21-2000002", "H", self.abuelo, self.otra, owner=self.ana, name="Luna")
        self.ajena = self.bird("BE-21-2000003", "H", owner=self.ana)
        for pigeon in (self.macho, self.media, self.ajena):
            services.track(self.ana, pigeon)
        self.client.force_login(self.ana)

    def bird(self, ring, sex, sire=None, dam=None, owner=None, name=""):
        return Pigeon.objects.create(ring=ring, sex=sex, sire=sire, dam=dam, owner=owner, name=name,
                                     link_status=VERIFIED)

    def url(self, **query):
        return reverse("web:pairing") + ("?" + "&".join(f"{k}={v}" for k, v in query.items()) if query else "")

    # ------------------------------------------------------------ acceso
    def test_needs_an_account(self):
        self.client.logout()
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/cuenta/entrar/", response["Location"])

    def test_empty_page_explains_and_is_not_indexed(self):
        response = self.client.get(self.url())
        self.assertContains(response, "Cómo leer el resultado")
        self.assertContains(response, '<meta name="robots" content="noindex">')
        self.assertContains(response, '<option value="BE-21-2000001" label="Rayo">')  # sus palomas, para elegir
        self.assertNotContains(response, 'id="resultado"')

    def test_another_account_cannot_use_my_birds_to_read_their_pedigree(self):
        self.client.force_login(self.eve)
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        html = response.content.decode()
        self.assertNotIn('id="resultado"', html)
        self.assertNotIn("BE-18-1000001", html)  # el abuelo común no se enseña
        self.assertNotIn('class="coi"', html)
        self.assertContains(response, reverse("web:pigeon", args=[self.macho.ring]) + "#desbloquear")
        # Con una sola paloma ajena tampoco hay candidatas.
        self.assertNotContains(self.client.get(self.url(macho="BE-21-2000001")), 'id="candidatas"')

    def test_unlocked_birds_can_be_used(self):
        until = timezone.now() + timedelta(days=5)
        for pigeon in (self.macho, self.media):
            PigeonAccess.objects.create(user=self.eve, pigeon=pigeon, expires_at=until)
        self.client.force_login(self.eve)
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, 'id="resultado"')
        self.assertContains(response, "12,50")

    def test_candidates_never_include_birds_from_other_lofts(self):
        hers = self.bird("BE-22-3000001", "H", owner=self.eve, name="Ajenísima")
        services.track(self.eve, hers)
        response = self.client.get(self.url(macho="BE-21-2000001"))
        self.assertNotContains(response, "BE-22-3000001")

    @override_settings(PAIRINGS_PER_USER_PER_HOUR=2)
    def test_limit_per_hour(self):
        address = self.url(macho="BE-21-2000001", hembra="BE-21-2000002")
        self.assertEqual(self.client.get(address).status_code, 200)
        self.assertEqual(self.client.get(address).status_code, 200)
        response = self.client.get(address)
        self.assertEqual(response.status_code, 429)
        self.assertNotContains(response, 'id="resultado"', status_code=429)
        self.assertEqual(self.client.get(self.url()).status_code, 200)  # la página vacía no cuenta

    # ------------------------------------------------------------ una pareja
    def test_half_siblings(self):
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, "12,50")
        self.assertContains(response, '<span class="chip bad">Alta</span>')
        self.assertContains(response, "La hembra es media hermana del macho.")
        self.assertContains(response, "BE-18-1000001")  # el antepasado que comparten
        self.assertContains(response, "Macho: gen. 2")
        self.assertContains(response, "100 %")  # todo viene de ese antepasado
        self.assertContains(response, "Gen. 2 · Abuelos")
        report = response.context["report"]
        self.assertEqual([row["pct"] for row in report["levels"]][:2], [100, 0])
        self.assertFalse(report["verified_differs"])

    def test_rings_are_accepted_as_written(self):
        response = self.client.get(self.url(macho="be 2021 2000001", hembra="BE21-2000002"))
        self.assertContains(response, "12,50")

    def test_unrelated_pair(self):
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000003"))
        self.assertContains(response, '<span class="chip ok">Baja</span>')
        self.assertContains(response, "Ninguno en el pedigrí que conocemos.")
        self.assertContains(response, "Faltan muchos antepasados")  # la hembra no tiene pedigrí: 0 % no es seguro

    def test_unverified_parents_show_a_second_figure(self):
        Pigeon.objects.filter(pk=self.media.pk).update(link_status=Pigeon.LinkStatus.PENDING)
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, "Solo con vínculos verificados")
        self.assertEqual(response.context["report"]["coi_verified"], 0.0)

    def test_birds_in_the_wrong_box_are_swapped(self):
        response = self.client.get(self.url(macho="BE-21-2000002", hembra="BE-21-2000001"))
        self.assertContains(response, "Estaban al revés")
        self.assertEqual(response.context["report"]["sire"], self.macho)
        self.assertContains(response, 'name="macho" value="BE-21-2000001"')

    def test_bad_input(self):
        cases = [
            (dict(macho="BE-21-2000001", hembra="BE-21-2000001"), "Escribe dos palomas distintas."),
            (dict(macho="BE-21-2000002", hembra="BE-21-2000003"), "Las dos figuran como hembras."),
            (dict(macho="BE-21-2000001", hembra="BE-99-0000009"), "No tenemos esa paloma."),
            (dict(macho="BE-21-2000001", hembra="sin+numeros"), "Esto no parece una anilla"),
        ]
        for query, message in cases:
            response = self.client.get(self.url(**query))
            self.assertContains(response, message)
            self.assertNotContains(response, 'id="resultado"')

    def test_bird_without_sex_is_taken_by_its_box(self):
        Pigeon.objects.filter(pk=self.ajena.pk).update(sex="")
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000003"))
        self.assertContains(response, "No sabemos el sexo de BE-21-2000003")

    def test_sold_bird_is_flagged(self):
        LoftBird.objects.filter(user=self.ana, pigeon=self.media).update(status=LoftBird.Status.SOLD)
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, "figura como «vendida» en tu palomar")

    def test_what_they_already_bred(self):
        other_hen = self.bird("BE-19-4000001", "H")
        self.bird("BE-23-5000001", "M", self.macho, self.media)
        self.bird("BE-23-5000002", "H", self.macho, other_hen)
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, "Juntos tienen 1 hijo registrado.")
        self.assertContains(response, reverse("web:pair", args=[self.macho.ring, self.media.ring]))
        self.assertContains(response, "El macho con otras hembras")
        self.assertContains(response, reverse("web:pair", args=[self.macho.ring, other_hen.ring]))
        self.assertNotContains(response, "La hembra con otros machos")

    # ------------------------------------------------------------ guardar la pareja
    def test_save_link_prefills_the_new_pair_form(self):
        year = Region.default().open_season(timezone.localdate())
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, f"crea antes el año {year}")
        services.season_for(self.ana, year)
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, f"Guardar como pareja de {year}")
        link = response.context["report"]["saving"]["url"]
        form = self.client.get(link)
        self.assertContains(form, 'name="sire" value="BE-21-2000001"')
        self.assertContains(form, 'name="dam" value="BE-21-2000002"')

    def test_pair_already_in_my_loft(self):
        season = services.season_for(self.ana, 2025)
        services.add_pair(season, 4, "BE-21-2000001", "BE-21-2000002")
        response = self.client.get(self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, "Ya es tu pareja 4 de 2025.")
        self.assertNotContains(response, "Guardar como pareja")
        # Y desde el palomar se llega a esta página.
        self.assertContains(self.client.get(reverse("web:season", args=[2025])), "Ver consanguinidad")
        self.assertTrue(Pair.objects.filter(season=season).exists())

    # ------------------------------------------------------------ candidatas
    def test_one_bird_lists_mates_from_my_loft(self):
        vendida = self.bird("BE-21-2000004", "H", owner=self.ana)
        LoftBird.objects.filter(pk=services.track(self.ana, vendida).pk).update(status=LoftBird.Status.SOLD)
        otro_macho = self.bird("BE-21-2000005", "M", owner=self.ana)
        services.track(self.ana, otro_macho)
        response = self.client.get(self.url(macho="BE-21-2000001"))
        self.assertContains(response, "Hembras de tu palomar para BE-21-2000001")
        rows = {row["pigeon"].ring: row["coi"] for row in response.context["suggest"]["rows"]}
        self.assertEqual(rows, {"BE-21-2000002": 12.5, "BE-21-2000003": 0.0})
        self.assertContains(response, self.url(macho="BE-21-2000001", hembra="BE-21-2000002").replace("&", "&amp;"))

    def test_candidates_can_be_sorted_by_inbreeding(self):
        Pigeon.objects.filter(pk=self.media.pk).update(score=90)
        by_score = self.client.get(self.url(macho="BE-21-2000001")).context["suggest"]["rows"]
        by_coi = self.client.get(self.url(macho="BE-21-2000001", orden="consanguinidad")).context["suggest"]["rows"]
        self.assertEqual([row["pigeon"].ring for row in by_score], ["BE-21-2000002", "BE-21-2000003"])
        self.assertEqual([row["pigeon"].ring for row in by_coi], ["BE-21-2000003", "BE-21-2000002"])

    def test_a_hen_lists_cocks_whatever_the_box(self):
        response = self.client.get(self.url(macho="BE-21-2000002"))
        self.assertContains(response, "Machos de tu palomar para BE-21-2000002")
        self.assertEqual([row["pigeon"].ring for row in response.context["suggest"]["rows"]], ["BE-21-2000001"])

    @override_settings(PAIRING_CANDIDATES=1)
    def test_long_lofts_are_cut_and_say_so(self):
        response = self.client.get(self.url(macho="BE-21-2000001"))
        self.assertEqual(len(response.context["suggest"]["rows"]), 1)
        self.assertContains(response, "Salen las 1 con más puntuación de 2.")

    def test_candidates_cost_a_fixed_number_of_queries(self):
        for number in range(20):
            hen = self.bird(f"BE-22-60000{number:02d}", "H", self.abuelo, self.otra, owner=self.ana)
            services.track(self.ana, hen)
        with self.assertNumQueries(16):  # no crece con el número de candidatas
            self.client.get(self.url(macho="BE-21-2000001"))

    # ------------------------------------------------------------ menú e idioma
    def test_menu_marks_the_page(self):
        html = self.client.get(self.url()).content.decode()
        self.assertIn(f'<a href="{reverse("web:pairing")}" aria-current="page">Emparejar</a>', html)
        self.assertContains(self.client.get(reverse("web:dashboard")), "Probar una pareja")

    def test_english(self):
        self.addCleanup(translation.activate, "es")
        response = self.client.get("/en" + self.url(macho="BE-21-2000001", hembra="BE-21-2000002"))
        self.assertContains(response, "Inbreeding of the youngster")
        self.assertContains(response, "12.50")
        self.assertContains(response, "The hen is the cock&#x27;s half-sister.")
        self.assertContains(response, "Gen. 2 · Grandparents")
