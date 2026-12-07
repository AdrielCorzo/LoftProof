import shutil
import tempfile
from types import SimpleNamespace
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import SecurityEvent, User
from legal.models import PolicyVersion
from legal.services import accept
from loft import services
from loft.models import LoftBird, Pair, PigeonNote, RecordUpload, SeasonBird
from loft.tests.test_services import page_jpeg
from pigeons.models import Pigeon
from races.models import Race, Result

MEDIA = tempfile.mkdtemp(prefix="lp-loft-")


def photo(**kwargs):
    return SimpleUploadedFile("registro.jpg", page_jpeg(**kwargs), content_type="image/jpeg")


AI = SimpleNamespace(model="claude-haiku-5-5", input_tokens=1700, output_tokens=250)
READ_OK = (True, "", {"pairs": [{"no": "1", "sire": "BE-21-6040011", "dam": "", "young": ["BE-25-6100101"]}],
                      "birds": [{"ring": "CU-24-0412", "name": "Rayo", "sex": "H"}]}, AI)


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_VERIFICATION_REQUIRED=False)
class LoftWebTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.user = User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana", loft_name="Loft Ana")
        for kind in PolicyVersion.Kind.values:
            accept(self.user, PolicyVersion.current(kind))
        self.client.force_login(self.user)

    def season_url(self, year=2025, **q):
        url = reverse("web:season", args=[year])
        return url + ("?" + "&".join(f"{k}={v}" for k, v in q.items()) if q else "")

    def test_dashboard_years_and_create_year(self):
        response = self.client.get(reverse("web:dashboard"))
        self.assertContains(response, "Mi palomar por años")
        response = self.client.post(reverse("web:seasons"), {"year": 2025})
        self.assertRedirects(response, self.season_url())
        self.assertContains(self.client.get(reverse("web:dashboard")), "2025")
        self.assertEqual(self.client.get(self.season_url(2024)).status_code, 404)

    def test_other_users_cannot_see_my_year(self):
        services.season_for(self.user, 2025)
        intruder = User.objects.create_user("eve@example.com", "paloma-mensajera-77", name="Eve")
        self.client.force_login(intruder)
        self.assertEqual(self.client.get(self.season_url()).status_code, 404)

    def test_pairs_youngsters_and_birds_by_hand(self):
        services.season_for(self.user, 2025)
        response = self.client.post(reverse("web:season_add_pair", args=[2025]),
                                    {"number": 4, "sire": "be 2021 6040011", "dam": "BE-21-6040055"})
        self.assertEqual(response.status_code, 400)  # falta la casilla de declaración
        response = self.client.post(reverse("web:season_add_pair", args=[2025]),
                                    {"number": 4, "sire": "be 2021 6040011", "dam": "BE-21-6040055", "attest": "on"})
        pair = Pair.objects.get(number=4)
        self.assertRedirects(response, self.season_url() + "#pareja-4", fetch_redirect_response=False)
        response = self.client.post(reverse("web:pair_add_young", args=[2025, pair.pk]),
                                    {f"y{pair.pk}-rings": "BE 2025 6100101, BE-25-6100102", f"y{pair.pk}-attest": "on"})
        self.assertEqual(SeasonBird.objects.filter(pair=pair).count(), 2)
        page = self.client.get(self.season_url())
        self.assertContains(page, "Pareja 4")
        self.assertContains(page, "BE-25-6100102")
        self.assertContains(self.client.get(self.season_url(ver="pichones")), "BE-25-6100101")
        response = self.client.post(reverse("web:season_add_bird", args=[2025]),
                                    {"ring": "NL 2019 1543210", "category": "other", "sex": "M", "attest": "on"})
        self.assertRedirects(response, self.season_url(ver="otras"), fetch_redirect_response=False)
        self.assertContains(self.client.get(self.season_url(ver="otras")), "NL-19-1543210")
        self.assertContains(self.client.get(self.season_url(ver="todas")), "BE-21-6040055")

    def test_rings_are_shown_as_written_and_custom_rings_are_accepted(self):
        services.season_for(self.user, 2025)
        for ring in ("be 2025 6100101", "Ñandú 12/3"):
            response = self.client.post(reverse("web:season_add_bird", args=[2025]),
                                        {"ring": ring, "category": "loft", "attest": "on"})
            self.assertEqual(response.status_code, 302)
        custom = Pigeon.objects.get(ring="ÑANDÚ-12-3")
        self.assertEqual(custom.ring_display, "Ñandú 12/3")
        page = self.client.get(reverse("web:pigeon", args=[custom.ring]))
        self.assertContains(page, "Ñandú 12/3")
        standard = Pigeon.objects.get(ring="BE-25-6100101")
        self.assertContains(self.client.get(reverse("web:pigeon", args=[standard.ring])), "be 2025 6100101")
        # Se encuentra escrita de cualquier forma, y una dirección con otra forma lleva a la ficha.
        self.assertContains(self.client.get(reverse("web:search"), {"q": "ñandú 12-3"}), "Ñandú 12/3")
        self.assertContains(self.client.get(reverse("web:search"), {"q": "BE256100101"}), "be 2025 6100101")
        self.assertRedirects(self.client.get(reverse("web:pigeon", args=["BE256100101"])),
                             reverse("web:pigeon", args=["BE-25-6100101"]), fetch_redirect_response=False)
        # Sin ningún número no es una anilla.
        self.client.post(reverse("web:season_add_bird", args=[2025]),
                         {"ring": "sin anilla", "category": "loft", "attest": "on"})
        self.assertFalse(Pigeon.objects.filter(ring="SIN-ANILLA").exists())

    def test_account_in_review_cannot_write(self):
        services.season_for(self.user, 2025)
        User.objects.filter(pk=self.user.pk).update(status=User.Status.REVIEW)
        self.client.post(reverse("web:season_add_bird", args=[2025]),
                         {"ring": "NL 2019 1543210", "category": "loft", "attest": "on"})
        self.assertFalse(Pigeon.objects.exists())

    def _upload(self, **kwargs):
        services.season_for(self.user, 2025)
        return self.client.post(reverse("web:record_upload", args=[2025]), {"photo": photo(**kwargs)})

    @mock.patch("loft.processing.read_records")
    def test_blurry_photo_is_rejected_without_ai(self, reader):
        response = self._upload(blur=5)
        self.assertEqual(response.status_code, 422)
        self.assertContains(response, "borrosa", status_code=422)
        reader.assert_not_called()
        upload = RecordUpload.objects.get()
        self.assertEqual((upload.status, upload.problem, upload.checked_by, upload.ai_used),
                         ("rejected", "blurry", "local", False))
        self.assertFalse(upload.photo)

    @mock.patch("loft.processing.read_records", return_value=(False, "glare", {"pairs": [], "birds": []}, AI))
    def test_ai_asks_for_another_photo(self, reader):
        response = self._upload()
        self.assertContains(response, "reflejos", status_code=422)
        self.assertFalse(SecurityEvent.objects.exists())  # una foto con reflejos no es una infracción

    @mock.patch("loft.processing.read_records", return_value=(False, "not_records", {"pairs": [], "birds": []}, AI))
    def test_not_records_counts_as_bad_image(self, reader):
        self._upload()
        self.assertEqual(SecurityEvent.objects.filter(kind="bad_image").count(), 1)

    @mock.patch("loft.processing.read_records", return_value=READ_OK)
    def test_photo_review_requires_filling_blanks_and_confirmation(self, reader):
        response = self._upload()
        upload = RecordUpload.objects.get()
        self.assertRedirects(response, reverse("web:record_review", args=[upload.public_id]))
        page = self.client.get(reverse("web:record_review", args=[upload.public_id]))
        self.assertContains(page, "field fill")  # la hembra quedó en blanco: hay que rellenarla
        self.assertEqual(self.client.get(reverse("web:record_photo", args=[upload.public_id])).status_code, 200)
        form = {
            "pairs-TOTAL_FORMS": 1, "pairs-INITIAL_FORMS": 1, "pairs-MIN_NUM_FORMS": 0, "pairs-MAX_NUM_FORMS": 80,
            "pairs-0-number": 1, "pairs-0-sire": "BE-21-6040011", "pairs-0-dam": "", "pairs-0-young": "BE-25-6100101",
            "birds-TOTAL_FORMS": 2, "birds-INITIAL_FORMS": 1, "birds-MIN_NUM_FORMS": 0, "birds-MAX_NUM_FORMS": 220,
            "birds-0-ring": "CU-24-0412", "birds-0-name": "Rayo", "birds-0-sex": "H", "birds-0-category": "loft",
            "birds-1-ring": "", "birds-1-category": "loft",
        }
        response = self.client.post(reverse("web:record_review", args=[upload.public_id]), {**form, "attest": "on"})
        self.assertEqual(response.status_code, 400)  # la hembra en blanco
        self.assertFalse(Pair.objects.exists())
        form["pairs-0-dam"] = "BE-21-6040055"
        response = self.client.post(reverse("web:record_review", args=[upload.public_id]), form)
        self.assertEqual(response.status_code, 400)  # falta la casilla
        response = self.client.post(reverse("web:record_review", args=[upload.public_id]), {**form, "attest": "on"})
        self.assertRedirects(response, self.season_url(), fetch_redirect_response=False)
        upload.refresh_from_db()
        self.assertEqual(upload.status, "saved")
        self.assertIsNotNone(upload.attested_at)
        pair = Pair.objects.get()
        self.assertEqual(pair.youngsters.get().pigeon.ring, "BE-25-6100101")
        self.assertTrue(SeasonBird.objects.filter(pigeon__ring="CU-24-0412").exists())

    @mock.patch("loft.processing.read_records", return_value=READ_OK)
    def test_review_saves_all_or_nothing(self, reader):
        self._upload()
        upload = RecordUpload.objects.get()
        Pigeon.objects.create(ring="CU-24-0412", sex="M", owner=self.user)  # la foto dice hembra
        form = {
            "pairs-TOTAL_FORMS": 1, "pairs-INITIAL_FORMS": 1, "pairs-MIN_NUM_FORMS": 0, "pairs-MAX_NUM_FORMS": 80,
            "pairs-0-number": 1, "pairs-0-sire": "BE-21-6040011", "pairs-0-dam": "BE-21-6040055", "pairs-0-young": "",
            "birds-TOTAL_FORMS": 1, "birds-INITIAL_FORMS": 1, "birds-MIN_NUM_FORMS": 0, "birds-MAX_NUM_FORMS": 220,
            "birds-0-ring": "CU-24-0412", "birds-0-sex": "H", "birds-0-category": "loft", "attest": "on",
        }
        response = self.client.post(reverse("web:record_review", args=[upload.public_id]), form)
        self.assertContains(response, "No se guardó nada", status_code=400)
        self.assertFalse(Pair.objects.exists())
        self.assertFalse(Pigeon.objects.filter(ring="BE-21-6040011").exists())

    def test_ai_quota_is_shared(self):
        services.season_for(self.user, 2025)
        with override_settings(AI_READS_PER_USER_PER_DAY=1):
            RecordUpload.objects.create(user=self.user, season=self.user.seasons.get(), ai_used=True)
            self.assertEqual(services.ai_reads_left(self.user), 0)
            self.assertContains(self.client.get(reverse("web:upload_start")), "Te quedan 0 lecturas")


@override_settings(MEDIA_ROOT=MEDIA)
class SearchPanelTests(TestCase):
    def setUp(self):
        call_command("cargar_politicas", verbosity=0)
        self.user = User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana", loft_name="Loft Ana")
        self.client.force_login(self.user)
        season = services.season_for(self.user, 2025)
        self.pair, _ = services.add_pair(season, 1, "BE-21-6040011", "BE-21-6040055")
        self.young = services.add_youngster(self.pair, "BE-25-6100101")[0].pigeon
        self.cousinish = Pigeon.objects.create(ring="NL-25-1000001", sire=self.pair.sire, name="Medio",
                                               link_status=Pigeon.LinkStatus.PENDING)
        race = Race.objects.create(name="Gran Derby", date="2025-11-22", country="PR", tier="final", field_size=2000,
                                   permission="allowed", source_status="imported")
        hidden = Race.objects.create(name="Carrera sin permiso", date="2025-10-01", country="PR", field_size=100,
                                     permission="not_allowed")
        Result.objects.create(race=race, pigeon=self.young, rank=3)
        Result.objects.create(race=hidden, pigeon=self.young, rank=1)
        self.stranger = Pigeon.objects.create(ring="DE-22-0101010", owner_label="Otro")

    def test_mine_scope_lists_everything_i_had(self):
        response = self.client.get(reverse("web:search"), {"mias": "1"})
        rings = {p.ring for p in response.context["page"].object_list}
        self.assertEqual(rings, {"BE-21-6040011", "BE-21-6040055", "BE-25-6100101"})
        services.add_note(self.user, self.young, "sold", "A Pedro")
        response = self.client.get(reverse("web:search"), {"mias": "1", "sit": "sold"})
        self.assertEqual([p.ring for p in response.context["page"].object_list], ["BE-25-6100101"])
        response = self.client.get(reverse("web:search"), {"mias": "", "q": "DE-22"})
        self.assertEqual([p.ring for p in response.context["page"].object_list], ["DE-22-0101010"])

    def test_panel_shows_score_relatives_and_allowed_results(self):
        response = self.client.get(reverse("web:search"), {"mias": "1", "q": "6100101"})
        panel = response.context["panel"]
        self.assertEqual(panel["pigeon"], self.young)
        self.assertContains(response, "Gran Derby")
        self.assertNotContains(response, "Carrera sin permiso")
        verified = {row["p"].ring for g in panel["verified"] for row in g["rows"]}
        self.assertEqual(verified, {"BE-21-6040011", "BE-21-6040055"})
        unverified = {row["p"].ring for g in panel["unverified"] for row in g["rows"]}
        self.assertEqual(unverified, {"NL-25-1000001"})
        self.assertContains(response, "Mis notas")
        # Elegir a un pariente muestra su información.
        response = self.client.get(reverse("web:search"), {"mias": "1", "q": "6100101", "sel": "BE-21-6040011"})
        self.assertEqual(response.context["panel"]["pigeon"], self.pair.sire)
        self.assertContains(response, "Hijos")

    def test_notes_are_private(self):
        url = reverse("web:pigeon_note", args=[self.young.ring])
        self.client.post(url, {"category": "gifted", "body": "A mi hermano", "happened_on": "2026-01-10"})
        self.assertEqual(LoftBird.objects.get(user=self.user, pigeon=self.young).status, "gifted")
        self.assertContains(self.client.get(reverse("web:search"), {"sel": self.young.ring}), "A mi hermano")
        other = User.objects.create_user("eve@example.com", "paloma-mensajera-77", name="Eve")
        self.client.force_login(other)
        response = self.client.get(reverse("web:search"), {"sel": self.young.ring})
        self.assertNotContains(response, "A mi hermano")
        self.client.post(url, {"category": "sold", "body": "mentira"})
        self.assertFalse(PigeonNote.objects.filter(user=other).exists())
        self.assertEqual(self.client.get(reverse("web:search"), {"sel": "XX-00-000"}).context["sel_missing"], True)
