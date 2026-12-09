import shutil
import tempfile
from io import BytesIO
from types import SimpleNamespace
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation
from PIL import Image

from accounts.models import User
from ledger.models import LedgerEntry
from legal.models import PolicyAcceptance, PolicyVersion
from legal.services import new_draft_from, publish
from loft.models import LoftBird
from pedigrees.models import PedigreeUpload
from pigeons.models import Pigeon

MEDIA = tempfile.mkdtemp(prefix="lp-media-")


def jpeg_file():
    out = BytesIO()
    Image.new("RGB", (800, 600), "white").save(out, format="JPEG")
    return SimpleUploadedFile("pedigri.jpg", out.getvalue(), content_type="image/jpeg")


def fake_reader(jpeg_bytes):
    root = {"ring": "BE-25-6100101", "raw": "BE 2025 6100101", "name": "Storm Jr", "sex": "M", "year": "2025"}
    nodes = {"S": {"ring": "BE-21-6040011", "raw": "21-BELG-6040011", "name": "Storm", "conf": 0.95},
             "D": {"ring": "BE-21-6040055", "raw": "21-BELG-6040055", "name": "Iskra", "conf": 0.6}}
    return root, nodes, SimpleNamespace(model="claude-haiku-5-5", input_tokens=1600, output_tokens=300)


@override_settings(MEDIA_ROOT=MEDIA, SIGNUP_OPEN=False, SIGNUP_INVITE_CODE="palomas-2026")
class WebFlowTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)

    def signup(self, **extra):
        data = {"name": "Ana", "loft_name": "Loft Ana", "email": "ana@example.com", "country": "CU", "role": "breeder",
                "password1": "paloma-mensajera-77", "password2": "paloma-mensajera-77", "invite_code": "palomas-2026",
                "accept": "on"}
        data.update(extra)
        return self.client.post(reverse("web:signup"), data)

    def test_public_pages(self):
        for url in ("/", reverse("web:login"), reverse("web:signup"), reverse("web:policy", args=["terms"]),
                    reverse("web:policy", args=["privacy"]), reverse("web:policy", args=["sources"])):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        page = self.client.get(reverse("web:policy", args=["terms"]))
        self.assertNotContains(page, "<mark>")
        self.assertContains(page, "contact@loftproof.cloud")
        self.assertEqual(self.client.get(reverse("web:policy_version", args=["terms", 1])).status_code, 404)

    @override_settings(SIGNUP_INVITE_CODE="")
    def test_signup_closed_without_code(self):
        self.assertContains(self.client.get(reverse("web:signup")), "Acceso anticipado")

    def test_signup_needs_code_terms_and_records_acceptance(self):
        self.assertContains(self.signup(invite_code="otro"), "no es válido")
        self.assertContains(self.signup(accept=""), "debes aceptar")
        response = self.signup()
        self.assertRedirects(response, reverse("web:dashboard"))
        user = User.objects.get(email="ana@example.com")
        self.assertEqual(PolicyAcceptance.objects.filter(user=user).count(), 3)
        self.assertTrue(LedgerEntry.objects.filter(action="user.signup", actor=user).exists())
        self.assertEqual(user.country, "CU")

    def test_login_is_throttled(self):
        User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana")
        for _ in range(5):
            self.client.post(reverse("web:login"), {"username": "ana@example.com", "password": "mal"})
        response = self.client.post(reverse("web:login"), {"username": "ana@example.com", "password": "paloma-mensajera-77"})
        self.assertContains(response, "Demasiados intentos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_policy_gate_blocks_uploads_until_accepted(self):
        self.signup()
        terms = PolicyVersion.current("terms")
        major = new_draft_from(terms)
        major.requires_acceptance = True
        major.save()
        publish(major)
        response = self.client.get(reverse("web:upload_start"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("web:accept_policies"), response["Location"])
        self.assertContains(self.client.get("/"), "Actualizamos nuestras políticas")
        self.client.post(reverse("web:accept_policies"), {"accept": "on", "next": reverse("web:upload_start")})
        self.assertEqual(self.client.get(reverse("web:upload_start")).status_code, 200)

    @mock.patch("pedigrees.processing.read_image", side_effect=fake_reader)
    def test_full_upload_flow(self, _reader):
        self.signup()
        vanroy = User.objects.create_user("vr@example.com", "clave-segura-123", name="Jan", loft_name="Van Roy")
        Pigeon.objects.create(ring="BE-21-6040011", name="Storm", sex="M", owner=vanroy, link_status="verified")
        response = self.client.post(reverse("web:upload_start"), {"photo": jpeg_file()})
        upload = PedigreeUpload.objects.get()
        self.assertRedirects(response, reverse("web:upload_review", args=[upload.public_id]))
        self.assertEqual(upload.ai_model, "claude-haiku-5-5")

        review = self.client.get(reverse("web:upload_review", args=[upload.public_id]))
        self.assertContains(review, "BE-21-6040011")
        self.assertContains(review, "anc low")  # la madre se leyó con poca confianza

        photo = self.client.get(reverse("web:upload_photo", args=[upload.public_id]))
        self.assertEqual(photo["Content-Type"], "image/jpeg")

        data = {"ring": "be 2025 6100101", "name": "Storm Jr", "sex": "M", "year": "2025",
                "ring_S": "21-BELG-6040011", "name_S": "Storm", "ring_D": "BE-21-6040055", "name_D": "Iskra"}
        self.assertContains(self.client.post(reverse("web:upload_review", args=[upload.public_id]), data),
                            "Marca la casilla de declaración")
        data["attest"] = "on"
        response = self.client.post(reverse("web:upload_review", args=[upload.public_id]), data)
        self.assertRedirects(response, reverse("web:upload_result", args=[upload.public_id]))
        result = self.client.get(reverse("web:upload_result", args=[upload.public_id]))
        self.assertContains(result, "Sin prueba todavía")
        self.assertContains(result, "Anilla nueva")
        self.assertContains(result, "¿Cuáles tienes en tu palomar?")
        self.assertContains(result, 'name="loft" value="root" checked')
        self.assertContains(result, 'name="loft" value="D"')
        self.assertContains(result, "Registrada por otro palomar.")  # el padre es de Van Roy: sin casilla

        response = self.client.post(reverse("web:upload_result", args=[upload.public_id]),
                                    {"loft_choice": "1", "loft": ["root", "D"]})
        self.assertRedirects(response, reverse("web:pigeon", args=["BE-25-6100101"]))
        page = self.client.get(reverse("web:pigeon", args=["BE-25-6100101"]))
        self.assertContains(page, "Storm Jr")
        self.assertContains(page, "Loft Ana")
        self.assertContains(self.client.get(reverse("web:dashboard")), "BE-25-6100101")
        self.assertEqual(set(LoftBird.objects.filter(user__email="ana@example.com").values_list("pigeon__ring", flat=True)),
                         {"BE-25-6100101", "BE-21-6040055"})

        # Otra cuenta no puede ver la foto ni la subida.
        self.client.logout()
        self.client.force_login(vanroy)
        self.assertEqual(self.client.get(reverse("web:upload_photo", args=[upload.public_id])).status_code, 404)

    def test_daily_ai_limit(self):
        self.signup()
        user = User.objects.get(email="ana@example.com")
        PedigreeUpload.objects.bulk_create([PedigreeUpload(user=user, ai_used=True) for _ in range(10)])
        page = self.client.get(reverse("web:upload_start"))
        self.assertContains(page, "Te quedan 0 lecturas")
        response = self.client.post(reverse("web:upload_start"), {"photo": jpeg_file()})
        self.assertContains(response, "límite de lecturas")

    def test_manual_entry_without_photo(self):
        self.signup()
        response = self.client.post(reverse("web:upload_start"), {"manual": "1"})
        upload = PedigreeUpload.objects.get()
        self.assertRedirects(response, reverse("web:upload_review", args=[upload.public_id]))
        self.assertFalse(upload.ai_used)

    def test_pigeon_page_accepts_printed_ring(self):
        Pigeon.objects.create(ring="NL-12-1999319", name="Vos Marietje")
        response = self.client.get("/paloma/12-NL-1999319/")
        self.assertRedirects(response, "/paloma/NL-12-1999319/")

    def test_english(self):
        self.addCleanup(translation.activate, "es")
        page = self.client.get("/en/")
        self.assertContains(page, "Racing pigeon pedigrees and digital loft")
        self.assertContains(page, 'lang="en"')
        self.assertContains(self.client.get("/en/politicas/terms/"), "Terms of Use")


@override_settings(MEDIA_ROOT=MEDIA)
class SearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from races.models import Race, Result

        cls.user = User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana", loft_name="Loft Ana")
        cls.storm = Pigeon.objects.create(ring="BE-25-6100101", name="Storm Jr", sex="M", owner_label="Van Roy Duiven",
                                          link_status="verified", score=72)
        Pigeon.objects.create(ring="NL-17-1543210", name="Kanon Jr", sex="M", owner_label="De Vos", score=55)
        Pigeon.objects.create(ring="CU-25-0412", name="Rayo", sex="H", owner_label="Loft Sanabria", score=48)
        race = Race.objects.create(name="Gran Derby", date="2025-11-22", country="PR", tier="final", field_size=2000,
                                   permission="allowed", source_status="imported")
        Result.objects.create(race=race, pigeon=cls.storm, rank=3)
        Pigeon.objects.update(scored=True)

    def setUp(self):
        call_command("cargar_politicas", verbosity=0)
        from legal.services import accept

        for kind in PolicyVersion.Kind.values:
            accept(self.user, PolicyVersion.current(kind))
        self.client.force_login(self.user)

    def rings(self, **params):
        response = self.client.get(reverse("web:search"), params)
        self.assertEqual(response.status_code, 200)
        return [p.ring for p in response.context["page"].object_list] if response.context["page"] else []

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("web:search")).status_code, 302)

    def test_text_search(self):
        self.assertEqual(self.rings(q="BE256100101"), ["BE-25-6100101"])
        self.assertEqual(self.rings(q="be 2025 6100101"), ["BE-25-6100101"])
        self.assertEqual(self.rings(q="6100"), ["BE-25-6100101"])
        self.assertEqual(self.rings(q="kanon"), ["NL-17-1543210"])
        self.assertEqual(self.rings(q="sanabria"), ["CU-25-0412"])
        self.assertEqual(self.rings(q="jr", en="name"), ["BE-25-6100101", "NL-17-1543210"])
        self.assertEqual(self.rings(q="vos", en="ring"), [])

    def test_filters_and_sorting(self):
        self.assertEqual(self.rings(pais="CU"), ["CU-25-0412"])
        self.assertEqual(self.rings(anio="2025", orden="ring"), ["BE-25-6100101", "CU-25-0412"])
        self.assertEqual(self.rings(sexo="H"), ["CU-25-0412"])
        self.assertEqual(self.rings(estado="verified"), ["BE-25-6100101"])
        self.assertEqual(self.rings(min="50"), ["BE-25-6100101", "NL-17-1543210"])
        self.assertEqual(self.rings(res="1"), ["BE-25-6100101"])
        self.assertEqual(self.rings(palomar="vos"), ["NL-17-1543210"])
        response = self.client.get(reverse("web:search"), {"pais": "CU", "min": "40"})
        self.assertContains(response, "Cuba ✕")
        self.assertContains(response, "?min=40")  # quitar el país deja el otro filtro

    def test_dashboard_shows_search_and_home_shows_photo(self):
        page = self.client.get(reverse("web:dashboard"))
        self.assertContains(page, 'action="/buscar/"')
        self.assertContains(page, 'name="estado"')
        self.assertContains(self.client.get("/"), "img/palomas-1200.jpg")

    def test_english_labels(self):
        self.addCleanup(translation.activate, "es")
        page = self.client.get("/en/buscar/", {"q": "storm"})
        self.assertContains(page, "Verified")
        self.assertContains(page, "Filters")


class ReaderTests(TestCase):
    def test_printed_ring_wins_over_ai_interpretation(self):
        from pedigrees.reader import read_image

        class Client:
            def __init__(self):
                self.messages = self

            def create(self, **kwargs):
                text = ('{"bird":{"ring":"US-18-ARPU-62109","raw":"AU 2018 ARPU 62109","name":"VOS 9","sex":"M","year":"2018"},'
                        '"ancestors":[{"pos":"S","ring":"NL-12-1999319","raw":"12-NL-1999319","name":"Vos","conf":0.9}]}')
                return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)],
                                       usage=SimpleNamespace(input_tokens=1, output_tokens=1))

        with override_settings(ANTHROPIC_API_KEY="x"):
            root, nodes, _ = read_image(b"jpeg", client=Client())
        # Se enseña tal como está impreso; la clave interna es la misma que con el formato de LoftProof.
        self.assertEqual(root["ring"], "AU 2018 ARPU 62109")
        self.assertEqual(nodes["S"]["ring"], "12-NL-1999319")
        from pedigrees.verify import canonical

        self.assertEqual(canonical(root["ring"]), "US-18-AU-ARPU-62109")
