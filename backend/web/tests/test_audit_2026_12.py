"""Auditoría de seguridad de diciembre de 2026: lo que se cerró y cómo se comprueba.

- Fotos: solo se abren con los lectores de JPEG, PNG y WebP (un TIFF, BMP o GIF nunca llega a su lector).
- Entrar: además de 5 fallos por email y conexión, como mucho 30 fallos por conexión con cualquier email.
- Registro: cada envío del formulario cuenta, también los que fallan (evita averiguar qué emails tienen cuenta).
"""
from io import BytesIO

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import User
from pedigrees import images

PASSWORD = "paloma-mensajera-77"


def picture(fmt, size=(900, 700)):
    out = BytesIO()
    Image.new("RGB", size, "white").save(out, format=fmt)
    return SimpleUploadedFile(f"foto.{fmt.lower()}", out.getvalue())


class ImageDecoderTests(TestCase):
    def test_accepted_formats_still_work(self):
        for fmt in ("JPEG", "PNG", "WEBP"):
            with self.subTest(fmt=fmt):
                jpeg = images.prepare(picture(fmt))
                self.assertTrue(jpeg.startswith(b"\xff\xd8"))  # sale siempre como JPEG

    def test_other_formats_never_reach_their_decoder(self):
        for fmt in ("TIFF", "BMP", "GIF", "PPM", "ICO"):
            with self.subTest(fmt=fmt), self.assertRaises(images.ImageError):
                images.prepare(picture(fmt, (64, 64)))

    def test_disguised_file_is_rejected(self):
        out = BytesIO()
        Image.new("RGB", (64, 64)).save(out, format="TIFF")
        with self.assertRaises(images.ImageError):
            images.prepare(SimpleUploadedFile("pedigri.jpg", out.getvalue(), content_type="image/jpeg"))


class LoginLimitPerConnectionTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("ana@example.com", PASSWORD, name="Ana")

    @override_settings(LOGIN_FAILURES_PER_IP=4)
    def test_many_emails_from_one_connection_are_stopped(self):
        for n in range(4):
            self.client.post(reverse("web:login"), {"username": f"otro{n}@example.com", "password": PASSWORD})
        response = self.client.post(reverse("web:login"), {"username": "ana@example.com", "password": PASSWORD})
        self.assertContains(response, "Demasiados intentos")
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(LOGIN_FAILURES_PER_IP=4)
    def test_other_connections_are_not_affected(self):
        for n in range(4):
            self.client.post(reverse("web:login"), {"username": f"otro{n}@example.com", "password": "mal"},
                             REMOTE_ADDR="203.0.113.7")
        response = self.client.post(reverse("web:login"), {"username": "ana@example.com", "password": PASSWORD},
                                    REMOTE_ADDR="198.51.100.9")
        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)

    @override_settings(LOGIN_FAILURES_PER_IP=4)
    def test_admin_login_has_the_same_limit(self):
        User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        url = reverse("admin:login")
        for n in range(4):
            self.client.post(url, {"username": f"otro{n}@example.com", "password": "mal"})
        response = self.client.post(url, {"username": "admin@example.com", "password": PASSWORD})
        self.assertContains(response, "Demasiados intentos")
        self.assertNotIn("_auth_user_id", self.client.session)


@override_settings(SIGNUP_OPEN=True, SIGNUP_ATTEMPTS_PER_IP_PER_HOUR=3)
class SignupAttemptsTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("ana@example.com", PASSWORD, name="Ana")

    def post(self, email):
        return self.client.post(reverse("web:signup"), {
            "name": "Eve", "loft_name": "Loft Eve", "email": email, "country": "US", "role": "breeder",
            "password1": PASSWORD, "password2": PASSWORD, "accept": "on"})

    def test_failed_attempts_count_too(self):
        for _ in range(3):
            self.assertContains(self.post("ana@example.com"), "Ya existe una cuenta")
        response = self.post("ana@example.com")
        self.assertContains(response, "Demasiados registros")
        self.assertNotContains(response, "Ya existe una cuenta")  # ya no dice si el email tiene cuenta
