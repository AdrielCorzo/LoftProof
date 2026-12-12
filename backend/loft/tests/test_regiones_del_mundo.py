"""Una región por país: datos sembrados, región habitual del criador, panel, página «Regiones», formularios y API."""
import json
from datetime import date
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from accounts.models import User
from legal.models import PolicyVersion
from legal.services import accept
from loft import deadlines, services
from loft.models import Pair, RecordUpload
from pigeons.models import Region
from web.forms_loft import PairForm, RecordConfirmForm
from web.tests.test_loft_web import MEDIA, READ_OK, photo

TODAY = date(2026, 12, 11)
PASSWORD = "paloma-mensajera-77"


def user(email, **extra):
    return User.objects.create_user(email, PASSWORD, name="Ana", loft_name="Loft " + email.split("@")[0], **extra)


class SeededRegionsTests(TestCase):
    def test_one_region_per_country_with_valid_dates(self):
        regions = list(Region.available())
        self.assertGreaterEqual(len(regions), 60)
        self.assertEqual(len({r.code for r in regions}), len(regions))
        for region in regions:
            region.full_clean()
            self.assertIn(region.continent, Region.Continent.values, region.code)
            self.assertEqual(region.countries, region.code.upper())
            self.assertTrue(region.notes, region.code)  # de dónde sale la fecha, o que es una estimación
            d = deadlines.dates_for(region, today=TODAY)
            self.assertTrue(d.is_open, region.code)
            self.assertGreater(d.deadline, TODAY, region.code)
            self.assertLessEqual((d.deadline - TODAY).days, 366, region.code)
            self.assertLess(d.breeding[0], d.deadline, region.code)  # se cría antes de que vuelen
            self.assertLess(d.young[0], d.young[1], region.code)
            self.assertGreater(d.old[0], d.young[1], region.code)  # la primera de adultas va después

    def test_united_states_keeps_its_dates_and_is_the_default(self):
        us = Region.objects.get(code="us")
        self.assertEqual((us.continent, us.dates_verified, us.position), ("na", True, 1))
        self.assertEqual(us.deadline(2027), date(2027, 8, 1))
        self.assertEqual(Region.default(), us)

    def test_dates_with_a_source_and_estimates(self):
        confirmed = set(Region.objects.filter(dates_verified=True).values_list("code", flat=True))
        self.assertEqual(confirmed, {"us", "ca", "be", "nl", "gb", "cn", "qa", "za", "au"})
        self.assertEqual(Region.objects.get(code="nl").deadline(2027), date(2027, 6, 15))
        self.assertEqual(Region.objects.get(code="gb").deadline(2027), date(2027, 7, 1))
        # Hemisferio sur: los pichones con anilla de 2026 vuelan en 2027.
        self.assertEqual(Region.objects.get(code="za").deadline(2026), date(2027, 6, 1))
        self.assertEqual(Region.objects.get(code="au").deadline(2026), date(2027, 3, 15))
        # Temporada de invierno: empieza a final de año y termina al siguiente.
        self.assertEqual(Region.objects.get(code="qa").young_season(2027), (date(2027, 12, 1), date(2028, 3, 31)))

    def test_grouped_by_continent_in_the_page_language(self):
        groups = Region.grouped(Region.available())
        self.assertEqual([str(label) for label, _rows in groups],
                         ["América del Norte y el Caribe", "América del Sur", "Europa", "Asia y Oriente Medio",
                          "África", "Oceanía"])
        north = [r.code for r in groups[0][1]]
        self.assertEqual(north[0], "us")  # orden menor que 10: fijada arriba
        self.assertEqual(north[1:], ["ca", "cu", "mx", "pr", "do"])  # Canadá, Cuba, México, Puerto Rico, República…
        with translation.override("en"):
            europe = [r.name for r in dict((str(k), v) for k, v in Region.grouped(Region.available()))["Europe"]]
        self.assertEqual(europe, sorted(europe, key=str.casefold))
        self.assertIn("Netherlands", europe)

    def test_regions_without_continent_go_last(self):
        Region.objects.create(code="isla", name_es="Isla", name_en="Island", active=True)
        label, rows = Region.grouped(Region.available())[-1]
        self.assertEqual((str(label), [r.code for r in rows]), ("Otras regiones", ["isla"]))


class HomeRegionTests(TestCase):
    def setUp(self):
        self.ana = user("ana@example.com")
        self.season = services.season_for(self.ana, 2027)

    def test_default_then_country_then_last_pair(self):
        self.assertEqual(deadlines.home_region(self.ana).code, "us")
        self.assertEqual(deadlines.home_region(None).code, "us")
        self.ana.country = "BE"
        self.ana.save()
        self.assertEqual(deadlines.home_region(self.ana).code, "be")
        services.add_pair(self.season, 1, "NL-21-1000001", "NL-21-1000002", region="nl")
        self.assertEqual(deadlines.home_region(self.ana).code, "nl")

    def test_country_without_region_falls_back_to_default(self):
        self.ana.country = "XX"
        self.ana.save()
        self.assertEqual(deadlines.home_region(self.ana).code, "us")

    def test_pair_without_region_goes_to_the_home_region(self):
        self.ana.country = "PT"
        self.ana.save()
        pair, _outcomes = services.add_pair(self.season, 1, "PT-21-1000001", "PT-21-1000002")
        self.assertEqual(pair.region.code, "pt")
        other, _outcomes = services.add_pair(self.season, 2, "PT-21-1000003", "PT-21-1000004", region="es")
        self.assertEqual(other.region.code, "es")
        third, _outcomes = services.add_pair(self.season, 3, "PT-21-1000005", "PT-21-1000006")
        self.assertEqual(third.region.code, "es")  # la de su última pareja

    def test_inactive_region_is_not_offered(self):
        Region.objects.filter(code="be").update(active=False)
        self.ana.country = "BE"
        self.ana.save()
        self.assertEqual(deadlines.home_region(self.ana).code, "us")
        with self.assertRaises(services.LoftError):
            services.pick_region(Region.objects.get(code="be"))

    def test_dashboard_cards_are_only_the_breeders_regions(self):
        self.assertEqual([d.region.code for d in deadlines.for_dashboard(self.ana, TODAY)], ["us"])
        services.add_pair(self.season, 1, "BE-21-1000001", "BE-21-1000002", region="be")
        services.add_pair(self.season, 2, "US-21-1000003", "US-21-1000004", region="us")
        eve = user("eve@example.com")
        services.add_pair(services.season_for(eve, 2027), 1, "DE-21-1000005", "DE-21-1000006", region="de")
        cards = deadlines.for_dashboard(self.ana, TODAY)
        self.assertEqual([d.region.code for d in cards], ["be", "us"])  # la que cierra antes, primero
        self.assertEqual([d.region.code for d in deadlines.for_dashboard(eve, TODAY)], ["de"])

    def test_dashboard_cards_have_a_limit(self):
        for number, code in enumerate(["be", "nl", "de", "fr", "gb", "es", "pt", "it"], start=1):
            services.add_pair(self.season, number, f"BE-21-20000{number}1", f"BE-21-20000{number}2", region=code)
        self.assertEqual(len(deadlines.for_dashboard(self.ana, TODAY)), deadlines.DASHBOARD_REGIONS)

    def test_all_regions_page_data(self):
        groups = deadlines.for_all(TODAY)
        self.assertEqual(sum(len(rows) for _label, rows in groups), Region.available().count())


class RegionFormsTests(TestCase):
    def test_pair_form_groups_regions_and_rejects_unknown_ones(self):
        form = PairForm(initial={"region": "be"})
        html = str(form["region"])
        self.assertIn('<optgroup label="Europa">', html)
        self.assertIn('<option value="be" selected>Bélgica</option>', html)
        data = {"number": 1, "sire": "BE-21-1000001", "dam": "BE-21-1000002", "attest": "on"}
        self.assertTrue(PairForm({**data, "region": "nl"}).is_valid())
        self.assertFalse(PairForm({**data, "region": "zz"}).is_valid())
        Region.objects.filter(code="nl").update(active=False)
        self.assertFalse(PairForm({**data, "region": "nl"}).is_valid())

    def test_record_confirm_form_region_is_optional_but_checked(self):
        self.assertTrue(RecordConfirmForm({"attest": "on"}).is_valid())
        self.assertTrue(RecordConfirmForm({"attest": "on", "region": "cu"}).is_valid())
        self.assertFalse(RecordConfirmForm({"attest": "on", "region": "zz"}).is_valid())


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_VERIFICATION_REQUIRED=False)
class RegionPagesTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.ana = user("ana@example.com", country="BE")
        for kind in PolicyVersion.Kind.values:
            accept(self.ana, PolicyVersion.current(kind))

    def tearDown(self):
        translation.activate("es")
        cache.clear()

    def test_regions_page_is_public_noindex_and_lists_every_country(self):
        page = self.client.get(reverse("web:regions"))
        self.assertEqual(page.status_code, 200)
        for text in ("Regiones y fechas para declarar", "Bélgica", "Estados Unidos", "Sudáfrica", "Fecha provisional",
                     "data-countdown=", "?region=be", 'content="noindex"', "js/regions.js",
                     "Crea tu cuenta gratis para declarar tus parejas"):
            self.assertContains(page, text)
        self.assertEqual(page.content.decode().count("data-region-name="), Region.available().count())
        english = self.client.get("/en" + reverse("web:regions"))
        for text in ("Regions and declaration dates", "Belgium", "Provisional date", "Europe"):
            self.assertContains(english, text)

    def test_confirmed_region_has_no_provisional_label(self):
        Region.objects.exclude(code="nl").update(active=False)
        page = self.client.get(reverse("web:regions"))
        self.assertContains(page, "Países Bajos")
        self.assertNotContains(page, 'class="chip pend">Fecha provisional</span></div>')
        Region.objects.filter(code="nl").update(dates_verified=False)
        self.assertContains(self.client.get(reverse("web:regions")), "Fecha provisional</span>\n        </div>")

    def test_dashboard_shows_my_region_and_links_to_all(self):
        self.client.force_login(self.ana)
        page = self.client.get(reverse("web:dashboard"))
        self.assertContains(page, "Bélgica · pichones")
        self.assertNotContains(page, "Estados Unidos · pichones")
        self.assertContains(page, "Fecha provisional", count=0)  # Bélgica tiene la fecha confirmada
        self.assertContains(page, reverse("web:regions"))

    def test_season_page_preselects_my_region_and_saves_the_chosen_one(self):
        self.client.force_login(self.ana)
        self.client.post(reverse("web:seasons"), {"year": 2027})
        page = self.client.get(reverse("web:season", args=[2027]))
        self.assertContains(page, '<option value="be" selected>Bélgica</option>')
        self.assertContains(page, '<optgroup label="Europa">')
        response = self.client.post(reverse("web:season_add_pair", args=[2027]), {
            "number": 1, "sire": "BE-21-1000001", "dam": "BE-21-1000002", "region": "cu", "attest": "on"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Pair.objects.get().region.code, "cu")
        page = self.client.get(reverse("web:season", args=[2027]))
        self.assertContains(page, "Cuba · pichones 2027")
        self.assertContains(page, "Fecha provisional")  # la de Cuba es una estimación
        self.assertContains(page, '<option value="cu" selected>Cuba</option>')  # ahora es su región habitual
        bad = self.client.post(reverse("web:season_add_pair", args=[2027]), {
            "number": 2, "sire": "BE-21-1000003", "dam": "BE-21-1000004", "region": "zz", "attest": "on"})
        self.assertEqual(Pair.objects.count(), 1)
        self.assertContains(bad, "Escoja una opción válida", status_code=bad.status_code)

    def test_ranking_filter_lists_regions_by_continent(self):
        page = self.client.get(reverse("web:ranking") + "?region=be")
        self.assertContains(page, '<optgroup label="Europa">')
        self.assertContains(page, '<option value="be" selected>Bélgica</option>')
        self.assertContains(page, "Estás viendo Bélgica")
        self.assertContains(page, reverse("web:regions"))
        self.assertContains(self.client.get(reverse("web:ranking") + "?region=zz"), "Estás viendo Estados Unidos")

    @mock.patch("loft.processing.read_records", return_value=READ_OK)
    def test_photo_review_saves_pairs_in_the_chosen_region(self, reader):
        self.client.force_login(self.ana)
        self.client.post(reverse("web:seasons"), {"year": 2025})
        self.client.post(reverse("web:record_upload", args=[2025]), {"photo": photo()})
        upload = RecordUpload.objects.get()
        url = reverse("web:record_review", args=[upload.public_id])
        page = self.client.get(url)
        self.assertContains(page, "Región donde vuelan los pichones de estas parejas")
        self.assertContains(page, '<option value="be" selected>Bélgica</option>')
        form = {
            "pairs-TOTAL_FORMS": 1, "pairs-INITIAL_FORMS": 1, "pairs-MIN_NUM_FORMS": 0, "pairs-MAX_NUM_FORMS": 80,
            "pairs-0-number": 1, "pairs-0-sire": "BE-21-6040011", "pairs-0-dam": "BE-21-6040055",
            "pairs-0-young": "BE-25-6100101",
            "birds-TOTAL_FORMS": 0, "birds-INITIAL_FORMS": 0, "birds-MIN_NUM_FORMS": 0, "birds-MAX_NUM_FORMS": 220,
            "attest": "on",
        }
        self.assertEqual(self.client.post(url, {**form, "region": "zz"}).status_code, 400)
        self.assertFalse(Pair.objects.exists())
        self.assertEqual(self.client.post(url, {**form, "region": "pt"}).status_code, 302)
        self.assertEqual(Pair.objects.get().region.code, "pt")


class RegionApiTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.ana = user("ana@example.com", country="GB")
        for kind in PolicyVersion.Kind.values:
            accept(self.ana, PolicyVersion.current(kind))

    def test_regions_endpoint_has_continent_and_provisional_flag(self):
        rows = json.loads(self.client.get("/api/v1/regions/").content)["results"]
        self.assertEqual(len(rows), Region.available().count())
        by_code = {row["code"]: row for row in rows}
        self.assertEqual((by_code["nl"]["continent"], by_code["nl"]["dates_verified"]), ("eu", True))
        self.assertEqual(by_code["nl"]["continent_name"], "Europa")
        self.assertFalse(by_code["cu"]["dates_verified"])
        self.assertIn("deadline", by_code["cu"]["deadlines"])

    def test_loft_deadlines_and_default_region_follow_the_account(self):
        self.client.force_login(self.ana)
        post = lambda path, data: self.client.post("/api/v1" + path, json.dumps(data), content_type="application/json")
        self.assertEqual(post("/loft/seasons/", {"year": 2027}).status_code, 201)
        seasons = json.loads(self.client.get("/api/v1/loft/seasons/").content)
        self.assertEqual([d["region"]["code"] for d in seasons["deadlines"]], ["gb"])
        created = post("/loft/seasons/2027/pairs/", {"sire": "GB-21-1000001", "dam": "GB-21-1000002", "attest": True})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(json.loads(created.content)["region"], "gb")
        wrong = post("/loft/seasons/2027/pairs/", {"sire": "GB-21-1000003", "dam": "GB-21-1000004", "region": "zz",
                                                   "attest": True})
        self.assertEqual(wrong.status_code, 400)
