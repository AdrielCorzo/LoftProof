import json
import re
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation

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
        cls.pigeon = Pigeon.objects.create(ring="BE-25-6100101", name="Rayo", sex="M", link_status="verified",
                                           score_results=3, scored=True)

    def test_home_ranking_and_pigeon_pages_are_indexable_with_canonical_and_social_tags(self):
        for url in [reverse("web:home"), reverse("web:ranking"), reverse("web:pigeon", args=[self.pigeon.ring])]:
            response = self.client.get(url)
            html = response.content.decode()
            self.assertEqual(response.status_code, 200, url)
            self.assertIn("index,follow", meta(html, "robots"), url)
            # Las fichas no se ceden para entrenar IA; el inicio y el ranking sí pueden citarse.
            self.assertEqual("noai" in meta(html, "robots"), "/paloma/" in url, url)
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

    def test_public_pages_show_only_the_loft_name_never_the_email_or_personal_name(self):
        owner = User.objects.create_user(email="privado@example.com", password="x-clave-larga-123",
                                         name="Juan Pérez", loft_name="")
        pigeon = Pigeon.objects.create(ring="BE-25-6100150", owner=owner, sex="M")
        self.assertEqual(pigeon.owner_label, "")
        for viewer in (None, self.user):
            if viewer:
                self.client.force_login(viewer)
            html = self.client.get(reverse("web:pigeon", args=[pigeon.ring])).content.decode()
            self.assertNotIn("privado@example.com", html)
            self.assertNotIn("Juan Pérez", html)
            self.assertIn("Palomar sin nombre", html)
        owner.loft_name = "Pérez Loft"
        owner.save()
        html = self.client.get(reverse("web:pigeon", args=[pigeon.ring])).content.decode()
        self.assertIn("Pérez Loft", html)
        self.assertNotIn("Juan Pérez", html)

    def test_pigeon_page_without_account_shows_only_the_basics(self):
        html = self.client.get(reverse("web:pigeon", args=[self.pigeon.ring])).content.decode()
        self.assertNotIn("Ver el pedigrí de 4 generaciones", html)
        self.assertNotIn(reverse("web:pedigree", args=[self.pigeon.ring]), html)

    def test_pigeon_page_shows_three_levels_of_information(self):
        pigeon = Pigeon.objects.create(ring="BE-25-6100160", name="Nube", sex="H", year=2025, link_status="verified",
                                       owner_label="Nube Loft", score=81.5, score_sprint=70.25, scored=True,
                                       score_results=3, attested_at=timezone.now())
        Pigeon.objects.create(ring="BE-25-6100161", dam=pigeon, sex="M")  # tiene más información que desbloquear
        url = reverse("web:pigeon", args=[pigeon.ring])
        status = pigeon.get_link_status_display()

        # Sin cuenta: anilla, nombre, sexo, año y palomar. Nada más.
        html = self.client.get(url).content.decode()
        for shown in ["BE-25-6100160", "Nube", "2025", "Nube Loft", "Crea tu cuenta gratis para ver más"]:
            self.assertIn(shown, html, shown)
        for hidden in ["81,50", "70,25", "Velocidad", "Puntuación familiar", status, "Pedigrí declarado como verdadero",
                       "resultados usados"]:
            self.assertNotIn(hidden, html, hidden)
        self.assertNotIn("81", meta(html, "description"))

        # Con cuenta: además la puntuación, sus 3 partes y la declaración. Sin el estado de verificación.
        self.client.force_login(self.user)
        html = self.client.get(url).content.decode()
        for shown in ["81,50", "70,25", "Velocidad", "Pedigrí declarado como verdadero"]:
            self.assertIn(shown, html, shown)
        self.assertNotIn(f'<span class="chip verified">{status}</span>', html)

        # Pagando (o si es suya): también el estado de verificación.
        pigeon.owner = self.user
        pigeon.save()
        html = self.client.get(url).content.decode()
        self.assertIn(f'<span class="chip verified">{status}</span>', html)

    def test_pigeon_api_shows_the_same_three_levels(self):
        url = f"/api/v1/pigeons/{self.pigeon.ring}/"
        body = self.client.get(url).json()
        data = body.get("data", body)
        for hidden in ["score", "score_sprint", "link_status", "open_disputes", "pairs", "country"]:
            self.assertNotIn(hidden, data, hidden)
        self.assertEqual(data["ring"], self.pigeon.ring)
        self.client.force_login(self.user)
        data = self.client.get(url).json()
        data = data.get("data", data)
        self.assertIn("score", data)
        self.assertIn("pairs", data)
        self.assertNotIn("link_status", data)
        self.assertNotIn("open_disputes", data)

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
        kinds = {item["@type"]: item for item in data["@graph"]}
        self.assertEqual(set(kinds), {"WebSite", "Organization", "WebPage", "FAQPage"})
        self.assertTrue(kinds["Organization"]["logo"].startswith("http://testserver/static/"))
        self.assertEqual(kinds["WebPage"]["url"], "http://testserver/")
        # Las preguntas del JSON-LD son las mismas que se ven en la página.
        for question in kinds["FAQPage"]["mainEntity"]:
            self.assertIn(question["name"], html)

    def test_robots_txt_blocks_ai_training_and_scrapers_and_hides_private_areas(self):
        body = self.client.get("/robots.txt").content.decode()
        training = body[:body.index("User-agent: OAI-SearchBot")]
        for bot in ["GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "Bytespider", "AhrefsBot"]:
            self.assertIn(f"User-agent: {bot}\n", training, bot)
        self.assertIn("Disallow: /\n", training)
        everyone = body[body.index("User-agent: *"):]
        for path in ["/cuenta/", "/pedigri/", "/buscar/", "/avisos/", "/pareja/", "/paloma/*/pedigri",
                     "/paloma/*/desbloquear", "/en/cuenta/", "/en/paloma/*/pedigri"]:
            self.assertIn(f"Disallow: {path}\n", everyone, path)
        # La ficha de paloma, el ranking y las páginas con noindex se pueden leer.
        for path in ["/paloma/\n", "/ranking/", "/politicas/", "/preguntas/", "/verificar/"]:
            self.assertNotIn(f"Disallow: {path}", everyone, path)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", body)

    def test_robots_txt_lets_ai_answer_engines_read_only_the_content_pages(self):
        body = self.client.get("/robots.txt").content.decode()
        group = body[body.index("User-agent: OAI-SearchBot"):body.index("User-agent: *")]
        for bot in ["OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User", "PerplexityBot"]:
            self.assertIn(f"User-agent: {bot}\n", group, bot)
        for path in ["/$", "/ranking/$", "/preguntas/$", "/en/$", "/en/ranking/$", "/llms.txt"]:
            self.assertIn(f"Allow: {path}\n", group, path)
        self.assertTrue(group.rstrip().endswith("Disallow: /"))
        self.assertNotIn("/paloma/", group)

    def test_llms_txt_summarizes_loftproof_with_real_figures_and_links(self):
        response = self.client.get("/llms.txt")
        body = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/plain"))
        self.assertTrue(body.startswith("# LoftProof\n\n> "))
        for link in ["http://testserver/", "http://testserver/en/", "http://testserver/en/ranking/",
                     "http://testserver/preguntas/"]:
            self.assertIn(f"]({link})", body, link)
        self.assertIn("1 credit = 1 US dollar", body)
        self.assertIn("used to train AI", body)

    def test_sitemap_index_lists_pages_and_pigeon_sections(self):
        body = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("<sitemapindex", body)
        self.assertIn("<loc>http://testserver/sitemap-paginas.xml</loc>", body)
        self.assertIn("<loc>http://testserver/sitemap-palomas.xml</loc>", body)

    def test_pages_sitemap_lists_home_and_ranking_in_both_languages(self):
        body = self.client.get("/sitemap-paginas.xml").content.decode()
        for path in ["/", "/en/", "/ranking/", "/en/ranking/"]:
            self.assertIn(f"<loc>http://testserver{path}</loc>", body, path)
        self.assertEqual(body.count("<loc>"), 4)
        self.assertIn('hreflang="x-default" href="http://testserver/ranking/"', body)
        for other in ["/preguntas/", "/politicas/", "/cuenta/", "/paloma/", "/verificar/"]:
            self.assertNotIn(other, body)

    def test_pigeon_sitemap_lists_only_pigeons_with_results_in_both_languages(self):
        Pigeon.objects.create(ring="BE-25-6100102", name="Vacía")  # sin resultados: página escasa
        Pigeon.objects.create(ring="BE-25-6100103", score_results=4, ranking_hidden=True)
        body = self.client.get("/sitemap-palomas.xml").content.decode()
        ring = self.pigeon.ring
        self.assertIn(f"<loc>http://testserver/paloma/{ring}/</loc>", body)
        self.assertIn(f"<loc>http://testserver/en/paloma/{ring}/</loc>", body)
        self.assertIn(f'hreflang="en" href="http://testserver/en/paloma/{ring}/"', body)
        self.assertIn("<lastmod>", body)
        self.assertEqual(body.count("<loc>"), 2)

    def test_pigeon_sitemap_pages_hold_every_pigeon_once(self):
        from web import sitemaps

        for i in range(4, 11):
            Pigeon.objects.create(ring=f"BE-25-61001{i:02d}", score_results=1)
        with mock.patch.object(sitemaps.PigeonSitemap, "limit", 4):
            locs = []
            for page in range(1, 6):
                response = self.client.get(f"/sitemap-palomas.xml?p={page}")
                if response.status_code == 404:
                    break
                locs += re.findall(r"<loc>(.*?)</loc>", response.content.decode())
        self.assertEqual(len(locs), 16)  # 8 palomas × 2 idiomas, sin repetir ni saltarse ninguna
        self.assertEqual(len(set(locs)), 16)

    def test_ai_training_and_scraper_agents_get_403_everywhere_but_robots_txt(self):
        for agent in ["Mozilla/5.0 (compatible; GPTBot/1.2; +https://openai.com/gptbot)",
                      "Mozilla/5.0 AppleWebKit/537.36 (compatible; ClaudeBot/1.0)", "CCBot/2.0", "Scrapy/2.11",
                      "Mozilla/5.0 (compatible; AhrefsBot/7.0)"]:
            for url in ["/", reverse("web:ranking"), reverse("web:pigeon", args=[self.pigeon.ring]), "/llms.txt"]:
                self.assertEqual(self.client.get(url, HTTP_USER_AGENT=agent).status_code, 403, (agent, url))
            self.assertEqual(self.client.get("/robots.txt", HTTP_USER_AGENT=agent).status_code, 200, agent)
        for agent in ["Googlebot/2.1 (+http://www.google.com/bot.html)", "Mozilla/5.0 (compatible; bingbot/2.0)",
                      "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) AppleWebKit/605.1.15 Safari/604.1"]:
            self.assertEqual(self.client.get("/ranking/", HTTP_USER_AGENT=agent).status_code, 200, agent)
            self.assertEqual(self.client.get(reverse("web:pigeon", args=[self.pigeon.ring]),
                                             HTTP_USER_AGENT=agent).status_code, 200, agent)

    def test_ai_answer_engines_read_content_pages_but_never_pigeon_data(self):
        agent = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.3"
        for url in ["/", "/en/", "/ranking/", "/en/ranking/", "/preguntas/", "/llms.txt", "/robots.txt"]:
            self.assertEqual(self.client.get(url, HTTP_USER_AGENT=agent).status_code, 200, url)
        for url in [reverse("web:pigeon", args=[self.pigeon.ring]), "/ranking/?p=2", reverse("web:signup"),
                    "/sitemap-palomas.xml"]:
            self.assertEqual(self.client.get(url, HTTP_USER_AGENT=agent).status_code, 403, url)
        for agent in ["Mozilla/5.0 (compatible; ChatGPT-User/1.0)", "Claude-User/1.0", "PerplexityBot/1.0"]:
            self.assertEqual(self.client.get("/ranking/", HTTP_USER_AGENT=agent).status_code, 200, agent)
            self.assertEqual(self.client.get(reverse("web:pigeon", args=[self.pigeon.ring]),
                                             HTTP_USER_AGENT=agent).status_code, 403, agent)

    @override_settings(PIGEON_PAGES_PER_IP_PER_HOUR=2)
    def test_real_googlebot_is_not_cut_by_the_hourly_limit_but_an_impostor_is(self):
        cache.clear()
        url = reverse("web:pigeon", args=[self.pigeon.ring])
        google = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
        with mock.patch("web.crawlers.socket.gethostbyaddr", return_value=("crawl-66-249-66-1.googlebot.com.", [], [])), \
                mock.patch("web.crawlers.socket.gethostbyname_ex", return_value=("x", [], ["66.249.66.1"])):
            codes = [self.client.get(url, HTTP_USER_AGENT=google, REMOTE_ADDR="66.249.66.1").status_code
                     for _ in range(4)]
        self.assertEqual(codes, [200, 200, 200, 200])
        with mock.patch("web.crawlers.socket.gethostbyaddr", return_value=("evil.example.com", [], [])):
            codes = [self.client.get(url, HTTP_USER_AGENT=google, REMOTE_ADDR="203.0.113.9").status_code
                     for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])

    def test_indexable_pages_follow_the_seo_geo_structure(self):
        from django.utils.html import strip_tags

        for url, h1 in [("/", "Pedigrí de palomas mensajeras y palomar digital"),
                        ("/ranking/", "Ranking de parejas reproductoras de palomas mensajeras")]:
            html = self.client.get(url).content.decode()
            title = re.search(r"<title>(.*?)</title>", html).group(1)
            self.assertLessEqual(len(title), 60, url)
            self.assertRegex(title, r"\(20\d\d\)$")
            self.assertIn(f"<h1>{h1}</h1>", html, url)
            answer = strip_tags(re.search(r'<p class="answer">(.*?)</p>', html, re.S).group(1))
            self.assertTrue(40 <= len(answer.split()) <= 70, (url, len(answer.split())))
            self.assertRegex(answer, r"\d")
            questions = re.findall(r"<summary><h3>(.*?)</h3>", html)
            self.assertTrue(5 <= len(questions) <= 7, (url, len(questions)))
            self.assertIn('"FAQPage"', html, url)
            self.assertIn('class="trust"', html, url)
        home = self.client.get("/").content.decode()
        h2s = [strip_tags(h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", home, re.S)]
        self.assertGreaterEqual(sum(h.strip().startswith("¿") for h in h2s), 4, h2s)
        self.assertNotIn('class="trust"', self.client.get("/ranking/?p=2").content.decode())

    def test_pigeon_page_has_breadcrumbs_visible_and_in_json_ld(self):
        html = self.client.get(reverse("web:pigeon", args=[self.pigeon.ring])).content.decode()
        self.assertIn('class="crumbs"', html)
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
        crumbs = next(item for item in data["@graph"] if item["@type"] == "BreadcrumbList")
        self.assertEqual([i["position"] for i in crumbs["itemListElement"]], [1, 2, 3])
        self.assertEqual(crumbs["itemListElement"][-1]["item"], f"http://testserver/paloma/{self.pigeon.ring}/")

    def test_english_pages_are_fully_translated(self):
        self.addCleanup(translation.activate, "es")
        html = self.client.get("/en/").content.decode()
        self.assertIn("<h1>Racing pigeon pedigrees and digital loft</h1>", html)
        self.assertNotIn("¿", re.sub(r"<script.*?</script>", "", html, flags=re.S))
        ranking_html = self.client.get("/en/ranking/").content.decode()
        self.assertNotIn("¿", re.sub(r"<script.*?</script>", "", ranking_html, flags=re.S))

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
                    self.assertLessEqual(len(str(title) % {"year": 2026}), 60, (lang, name))
                    self.assertTrue(70 <= len(str(description)) <= 160, (lang, name, len(str(description))))
                title, description = seo.pigeon_meta(self.pigeon)
                self.assertLessEqual(len(title), 62, lang)
                self.assertTrue(70 <= len(description) <= 160, (lang, len(description)))
        with translation.override("en"):
            self.assertNotEqual(str(seo.PAGES["home"][0]), "Pedigrí de palomas mensajeras: palomar digital gratis (%(year)s)")
            self.assertIn("Links verified", seo.pigeon_meta(self.pigeon)[1])

    def test_dashboard_puts_what_needs_attention_before_the_loft(self):
        self.client.force_login(self.user)
        html = self.client.get(reverse("web:dashboard")).content.decode()
        self.assertNotIn("atencion-h", html)
        PedigreeUpload.objects.create(user=self.user)
        html = self.client.get(reverse("web:dashboard")).content.decode()
        self.assertLess(html.index("atencion-h"), html.index("anios-h"))
        self.assertLess(html.index("anios-h"), html.index("buscar-h"))
        # Solo el botón «Subir» del menú y el de la barra inferior; la página ya no repite «Subir un pedigrí».
        self.assertEqual(html.count(f'href="{reverse("web:upload")}"'), 2)
        self.assertNotIn(reverse("web:upload_start"), html)
