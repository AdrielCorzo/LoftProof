import json
import re

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from accounts.models import User
from pedigrees.models import PedigreeUpload
from pigeons.models import Pigeon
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
        cls.pigeon = Pigeon.objects.create(ring="BE-25-6100101", name="Rayo", sex="M", link_status="verified")

    def test_home_ranking_and_pigeon_pages_are_indexable_with_canonical_and_social_tags(self):
        for url in [reverse("web:home"), reverse("web:ranking"), reverse("web:pigeon", args=[self.pigeon.ring])]:
            response = self.client.get(url)
            html = response.content.decode()
            self.assertEqual(response.status_code, 200, url)
            self.assertIn("index,follow", meta(html, "robots"), url)
            self.assertIn("noai", meta(html, "robots"), url)
            self.assertNotIn("X-Robots-Tag", response.headers, url)
            self.assertIn(f'<link rel="canonical" href="http://testserver{url}">', html, url)
            self.assertTrue(meta(html, "description"), url)
            self.assertEqual(meta(html, "og:title"), re.search(r"<title>(.*?)</title>", html).group(1), url)
            self.assertTrue(meta(html, "og:image").endswith(".png"), url)

    def test_everything_else_public_is_noindex(self):
        for name, args in [("web:faq", []), ("web:signup", []), ("web:verify_form", []), ("web:login", []),
                           ("web:policy", ["terms"]), ("web:policy", ["privacy"]), ("web:policy", ["sources"])]:
            url = reverse(name, args=args)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertEqual(meta(response.content.decode(), "robots"), "noindex", url)
            self.assertEqual(response.headers["X-Robots-Tag"], "noindex, nofollow", url)
            self.assertNotIn('rel="canonical"', response.content.decode(), url)

    def test_pigeon_page_has_its_own_title_and_description_and_one_address(self):
        html = self.client.get(reverse("web:pigeon", args=[self.pigeon.ring])).content.decode()
        title = re.search(r"<title>(.*?)</title>", html).group(1)
        self.assertIn(self.pigeon.ring, title)
        self.assertIn("Rayo", title)
        self.assertIn(self.pigeon.ring, meta(html, "description"))
        self.assertLessEqual(len(meta(html, "description")), 160)
        response = self.client.get(reverse("web:pigeon", args=[self.pigeon.ring.lower()]))
        self.assertRedirects(response, reverse("web:pigeon", args=[self.pigeon.ring]), status_code=301,
                             fetch_redirect_response=False)

    def test_pigeon_page_without_account_shows_only_the_basics(self):
        html = self.client.get(reverse("web:pigeon", args=[self.pigeon.ring])).content.decode()
        self.assertNotIn("Ver el pedigrí de 4 generaciones", html)
        self.assertNotIn(reverse("web:pedigree", args=[self.pigeon.ring]), html)

    def test_pages_in_both_languages_point_to_each_other(self):
        self.addCleanup(translation.activate, "es")
        for path, other in [("/ranking/", "/en/ranking/"), ("/en/ranking/", "/ranking/")]:
            html = self.client.get(path).content.decode()
            self.assertIn('hreflang="es" href="http://testserver/ranking/"', html, path)
            self.assertIn('hreflang="en" href="http://testserver/en/ranking/"', html, path)
            self.assertIn('hreflang="x-default" href="http://testserver/ranking/"', html, path)
            self.assertIn(f'<link rel="canonical" href="http://testserver{path}">', html, path)
        self.assertIn('lang="en"', self.client.get("/en/ranking/").content.decode())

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
                            (reverse("web:verify_pedigree", args=["ABCDEF12"]), 404), ("/no-existe/", 404),
                            (reverse("web:pigeon", args=["ZZ-00-0000000"]), 404),
                            (reverse("web:pigeon", args=[self.pigeon.ring]) + "?x=1", 200)]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, status, url)
            self.assertIn("noindex", response.headers["X-Robots-Tag"], url)
            self.assertIn("noindex", meta(response.content.decode(), "robots"), url)

    def test_filtered_ranking_is_not_indexed_but_its_links_are_followed(self):
        response = self.client.get(reverse("web:ranking") + "?p=2")
        self.assertEqual(response.headers["X-Robots-Tag"], "noindex, follow")
        self.assertEqual(meta(response.content.decode(), "robots"), "noindex,follow")

    def test_home_json_ld_is_valid(self):
        html = self.client.get(reverse("web:home")).content.decode()
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
        kinds = {item["@type"] for item in data["@graph"]}
        self.assertEqual(kinds, {"WebSite", "Organization"})
        self.assertTrue(data["@graph"][1]["logo"].startswith("http://testserver/static/"))

    def test_robots_txt_blocks_ai_and_scrapers_and_hides_private_areas(self):
        body = self.client.get("/robots.txt").content.decode()
        for bot in ["GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "PerplexityBot", "Bytespider", "AhrefsBot"]:
            self.assertIn(f"User-agent: {bot}\n", body, bot)
        everyone = body[body.index("User-agent: *"):]
        for path in ["/cuenta/", "/pedigri/", "/buscar/", "/avisos/", "/pareja/", "/paloma/*/pedigri",
                     "/paloma/*/desbloquear", "/en/cuenta/", "/en/paloma/*/pedigri"]:
            self.assertIn(f"Disallow: {path}\n", everyone, path)
        # La ficha de paloma, el ranking y las páginas con noindex se pueden leer.
        for path in ["/paloma/\n", "/ranking/", "/politicas/", "/preguntas/", "/verificar/"]:
            self.assertNotIn(f"Disallow: {path}", everyone, path)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", body)

    def test_sitemap_lists_home_and_ranking_in_both_languages(self):
        body = self.client.get("/sitemap.xml").content.decode()
        for path in ["/", "/en/", "/ranking/", "/en/ranking/"]:
            self.assertIn(f"<loc>http://testserver{path}</loc>", body, path)
        self.assertEqual(body.count("<loc>"), 4)
        for other in ["/preguntas/", "/politicas/", "/cuenta/", "/paloma/", "/verificar/"]:
            self.assertNotIn(other, body)

    def test_known_ai_and_scraper_agents_get_403_everywhere_but_robots_txt(self):
        for agent in ["Mozilla/5.0 (compatible; GPTBot/1.2; +https://openai.com/gptbot)",
                      "Mozilla/5.0 AppleWebKit/537.36 (compatible; ClaudeBot/1.0)", "CCBot/2.0", "Scrapy/2.11",
                      "Mozilla/5.0 (compatible; AhrefsBot/7.0)"]:
            for url in ["/", reverse("web:ranking"), reverse("web:pigeon", args=[self.pigeon.ring])]:
                self.assertEqual(self.client.get(url, HTTP_USER_AGENT=agent).status_code, 403, (agent, url))
            self.assertEqual(self.client.get("/robots.txt", HTTP_USER_AGENT=agent).status_code, 200, agent)
        for agent in ["Googlebot/2.1 (+http://www.google.com/bot.html)", "Mozilla/5.0 (compatible; bingbot/2.0)",
                      "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) AppleWebKit/605.1.15 Safari/604.1"]:
            self.assertEqual(self.client.get("/ranking/", HTTP_USER_AGENT=agent).status_code, 200, agent)

    @override_settings(SEARCHES_PER_USER_PER_HOUR=3)
    def test_signed_in_users_cannot_open_pigeon_pages_in_bulk(self):
        cache.clear()
        self.client.force_login(self.user)
        url = reverse("web:pigeon", args=[self.pigeon.ring])
        self.assertEqual([self.client.get(url).status_code for _ in range(4)], [200, 200, 200, 429])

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
                title, description = seo.pigeon_meta(self.pigeon)
                self.assertLessEqual(len(title), 62, lang)
                self.assertTrue(70 <= len(description) <= 160, (lang, len(description)))
        with translation.override("en"):
            self.assertNotEqual(str(seo.PAGES["home"][0]), "LoftProof · Pedigrí verificado de palomas mensajeras")
            self.assertIn("family score", seo.pigeon_meta(self.pigeon)[1])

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
