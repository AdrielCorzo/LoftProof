import json
import re

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from accounts.models import User
from pedigrees.models import PedigreeUpload
from web import seo


def meta(html, name):
    found = re.search(r'<meta (?:name|property)="%s" content="([^"]*)"' % re.escape(name), html)
    return found.group(1) if found else None


@override_settings(SIGNUP_OPEN=True)
class IndexingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_politicas", verbosity=0)
        cls.user = User.objects.create_user(email="criador@example.com", password="x-clave-larga-123", name="Ana")

    def test_public_pages_are_indexable_with_canonical_and_social_tags(self):
        for name in ["web:home", "web:ranking", "web:faq", "web:signup", "web:verify_form"]:
            response = self.client.get(reverse(name))
            html = response.content.decode()
            self.assertEqual(response.status_code, 200, name)
            self.assertIn("index,follow", meta(html, "robots"), name)
            self.assertNotIn("X-Robots-Tag", response.headers, name)
            self.assertIn(f'<link rel="canonical" href="http://testserver{reverse(name)}">', html, name)
            self.assertTrue(meta(html, "description"), name)
            self.assertEqual(meta(html, "og:title"), re.search(r"<title>(.*?)</title>", html).group(1), name)
            self.assertTrue(meta(html, "og:image").endswith(".png"), name)

    def test_policies_are_indexable(self):
        for kind in ["terms", "privacy", "sources"]:
            response = self.client.get(reverse("web:policy", args=[kind]))
            html = response.content.decode()
            self.assertIn("index,follow", meta(html, "robots"), kind)
            self.assertTrue(meta(html, "description"), kind)
            self.assertNotEqual(meta(html, "og:title"), "LoftProof", kind)

    def test_private_and_variable_pages_are_noindex(self):
        self.client.force_login(self.user)
        for url in [reverse("web:dashboard"), reverse("web:search"), reverse("web:credits"), reverse("web:upload_start"),
                    reverse("web:seasons"), reverse("web:notifications"), reverse("web:accept_policies")]:
            response = self.client.get(url)
            self.assertEqual(response.headers["X-Robots-Tag"], "noindex, nofollow", url)
            if response.status_code == 200:
                self.assertEqual(meta(response.content.decode(), "robots"), "noindex", url)
                self.assertNotIn('rel="canonical"', response.content.decode(), url)

    def test_filters_codes_and_missing_pages_are_noindex(self):
        for url, status in [(reverse("web:ranking") + "?p=2", 200), (reverse("web:signup") + "?inv=abc", 200),
                            (reverse("web:policy_version", args=["terms", 1]), 404),
                            (reverse("web:verify_pedigree", args=["ABCDEF12"]), 200), ("/no-existe/", 404)]:
            response = self.client.get(url)
            self.assertIn("noindex", response.headers["X-Robots-Tag"], url)
            self.assertEqual(meta(response.content.decode(), "robots"), "noindex", url)

    @override_settings(SIGNUP_OPEN=False)
    def test_closed_signup_is_noindex(self):
        response = self.client.get(reverse("web:signup"))
        self.assertEqual(meta(response.content.decode(), "robots"), "noindex")

    def test_home_json_ld_is_valid(self):
        html = self.client.get(reverse("web:home")).content.decode()
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
        kinds = {item["@type"] for item in data["@graph"]}
        self.assertEqual(kinds, {"WebSite", "Organization"})
        self.assertTrue(data["@graph"][1]["logo"].startswith("http://testserver/static/"))

    def test_robots_txt_hides_private_areas_and_points_to_sitemap(self):
        body = self.client.get("/robots.txt").content.decode()
        for path in ["/cuenta/palomar/", "/pedigri/", "/paloma/", "/buscar/", "/avisos/"]:
            self.assertIn(f"Disallow: {path}", body)
        self.assertNotIn("Disallow: /cuenta/registro", body)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", body)

    def test_sitemap_lists_only_public_pages(self):
        body = self.client.get("/sitemap.xml").content.decode()
        for name in ["web:home", "web:ranking", "web:faq", "web:signup", "web:verify_form"]:
            self.assertIn(f"<loc>http://testserver{reverse(name)}</loc>", body, name)
        self.assertIn("/politicas/terms/", body)
        for private in ["/cuenta/entrar/", "/buscar/", "/paloma/", "/pedigri/"]:
            self.assertNotIn(private, body)

    def test_favicon_redirects_to_the_icon(self):
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 301)
        self.assertIn("img/favicon.ico", response["Location"])

    def test_titles_and_descriptions_have_a_sensible_length_in_both_languages(self):
        for lang in ("es", "en"):
            with translation.override(lang):
                for name, (title, description) in seo.PAGES.items():
                    self.assertLessEqual(len(str(title)), 62, (lang, name))
                    self.assertTrue(70 <= len(str(description)) <= 160, (lang, name, len(str(description))))
                for kind, description in seo.POLICIES.items():
                    self.assertTrue(70 <= len(str(description)) <= 160, (lang, kind, len(str(description))))
        with translation.override("en"):
            self.assertNotEqual(str(seo.PAGES["home"][0]), "LoftProof · Pedigrí verificado de palomas mensajeras")

    def test_dashboard_puts_what_needs_attention_before_the_loft(self):
        self.client.force_login(self.user)
        html = self.client.get(reverse("web:dashboard")).content.decode()
        self.assertNotIn("atencion-h", html)
        PedigreeUpload.objects.create(user=self.user)
        html = self.client.get(reverse("web:dashboard")).content.decode()
        self.assertLess(html.index("atencion-h"), html.index("anios-h"))
        self.assertLess(html.index("anios-h"), html.index("buscar-h"))
        # Solo el botón del menú y la barra inferior; la página ya no repite «Subir un pedigrí».
        self.assertEqual(html.count(reverse("web:upload_start")), 2)
