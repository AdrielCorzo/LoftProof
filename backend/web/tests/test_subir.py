"""«Subir»: elegir qué se sube (palomar de un año o pedigrí) y cómo (foto o a mano)."""
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from loft.models import Season


class UploadHubTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="criador@example.com", password="x-clave-larga-123", name="Ana",
                                             loft_name="Palomar Ana")

    def test_hub_explains_both_options_and_the_menu_points_to_it(self):
        self.client.force_login(self.user)
        html = self.client.get(reverse("web:upload")).content.decode()
        for text in ("Mi palomar de un año", "Un pedigrí", "Con foto de la libreta", "Con foto del pedigrí",
                     "¿Por qué pasar la libreta a digital?", "¿Cómo funciona con una foto?"):
            self.assertIn(text, html)
        self.assertIn(f'href="{reverse("web:upload")}"', html)  # botón «Subir» de la cabecera y de la barra
        self.assertIn('aria-current="page"', html)

    def test_year_with_photo_opens_the_notebook_reader(self):
        self.client.force_login(self.user)
        year = timezone.localdate().year
        response = self.client.post(reverse("web:upload"), {"year": year, "modo": "foto"})
        self.assertRedirects(response, reverse("web:record_upload", args=[year]), fetch_redirect_response=False)
        self.assertTrue(Season.objects.filter(user=self.user, year=year).exists())

    def test_year_by_hand_opens_the_season(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("web:upload"), {"year": 2024, "modo": "mano"})
        self.assertRedirects(response, reverse("web:season", args=[2024]), fetch_redirect_response=False)

    def test_bad_year_shows_the_error(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("web:upload"), {"year": 1800, "modo": "mano"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Season.objects.filter(user=self.user).exists())

    def test_anonymous_post_goes_to_login(self):
        response = self.client.post(reverse("web:upload"), {"year": 2025, "modo": "foto"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("web:login"), response["Location"])

    def test_english(self):
        from django.utils import translation

        self.addCleanup(translation.activate, "es")
        self.client.force_login(self.user)
        html = self.client.get("/en" + reverse("web:upload")).content.decode()
        self.assertIn("What do you want to upload?", html)
        self.assertIn("Why move your loft book to digital?", html)
