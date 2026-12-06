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
from PIL import Image

from accounts.models import User
from ledger.models import LedgerEntry
from legal.models import PolicyAcceptance, PolicyVersion
from legal.services import new_draft_from, publish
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

    @mock.patch("web.views.read_image", side_effect=fake_reader)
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

        response = self.client.post(reverse("web:upload_result", args=[upload.public_id]))
        self.assertRedirects(response, reverse("web:pigeon", args=["BE-25-6100101"]))
        page = self.client.get(reverse("web:pigeon", args=["BE-25-6100101"]))
        self.assertContains(page, "Storm Jr")
        self.assertContains(page, "Loft Ana")
        self.assertContains(self.client.get(reverse("web:dashboard")), "BE-25-6100101")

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
        self.client.post(reverse("set_language"), {"language": "en", "next": "/"})
        page = self.client.get("/")
        self.assertContains(page, "How it works")
        self.assertContains(page, 'lang="en"')
        self.assertContains(self.client.get(reverse("web:policy", args=["terms"])), "Terms of Use")
