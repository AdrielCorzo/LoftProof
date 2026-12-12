import re

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from accounts.models import User
from notify.models import Notification


def links(html, css_class):
    """Textos de los enlaces dentro del <nav> o <div> con esa clase, en orden."""
    block = re.search(r'<(?:nav|div) class="%s"[^>]*>(.*?)</(?:nav|div)>' % css_class, html, re.S).group(1)
    return [re.sub(r"<[^>]+>|\s+", " ", a).strip() for a in re.findall(r"<a [^>]*>.*?</a>", block, re.S)]


@override_settings(SIGNUP_OPEN=True)
class NavTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="criador@example.com", password="x-clave-larga-123", name="Ana",
                                             loft_name="Palomar Ana")

    def login(self):
        self.client.force_login(self.user)

    def test_logged_in_menu_is_ordered_by_priority(self):
        self.login()
        html = self.client.get(reverse("web:dashboard")).content.decode()
        self.assertEqual(links(html, "nav"), ["Mi palomar", "Buscar", "Ranking", "Emparejar"])
        # La acción principal va primero entre las herramientas; la cuenta (con Salir) al final.
        tools = html[html.index('<div class="tools">'):html.index("</header>")]
        self.assertLess(tools.index('class="btn cta"'), tools.index('class="bell"'))
        self.assertLess(tools.index('class="bell"'), tools.index('class="credits"'))
        self.assertLess(tools.index('class="credits"'), tools.index('class="acct"'))
        self.assertIn(reverse("web:logout"), tools)
        self.assertNotIn(reverse("web:logout"), html[:html.index('<div class="tools">')])

    def test_ranking_is_reachable_when_logged_in(self):
        self.login()
        html = self.client.get(reverse("web:search")).content.decode()
        self.assertIn(reverse("web:ranking"), links_href(html, "nav"))
        self.assertIn(reverse("web:ranking"), links_href(html, "tabbar"))

    def test_tab_bar_has_the_five_main_destinations(self):
        self.login()
        html = self.client.get(reverse("web:dashboard")).content.decode()
        self.assertEqual(links(html, "tabbar"), ["Mi palomar", "Buscar", "Subir", "Ranking", "Avisos"])
        self.assertIn('<body class="has-tabs">', html)

    def test_current_section_is_marked(self):
        self.login()
        for name, label in [("web:dashboard", "Mi palomar"), ("web:search", "Buscar"), ("web:ranking", "Ranking"),
                            ("web:seasons", "Mi palomar"), ("web:upload_start", "Subir")]:
            html = self.client.get(reverse(name)).content.decode()
            tabs = re.search(r'<nav class="tabbar".*?</nav>', html, re.S).group(0)
            current = re.findall(r'aria-current="page"[^>]*>.*?<span>([^<]+)</span>\s*</a>', tabs, re.S)
            self.assertEqual(current, [label], name)

    def test_unread_notifications_show_in_bell_and_tab(self):
        self.login()
        Notification.objects.create(user=self.user, kind="service", title="Hola", body="Prueba")
        html = self.client.get(reverse("web:dashboard")).content.decode()
        self.assertEqual(html.count('<b class="badge">1</b>'), 2)

    def test_account_menu_shows_name_credits_and_language(self):
        self.login()
        html = self.client.get(reverse("web:dashboard")).content.decode()
        menu = re.search(r'<div class="menu">.*?</details>', html, re.S).group(0)
        self.assertIn("Palomar Ana", menu)
        self.assertIn("criador@example.com", menu)
        self.assertIn(reverse("web:credits"), menu)
        self.assertIn(reverse("web:pairing"), menu)  # en el móvil, «Emparejar» está en el menú de la cuenta
        self.assertIn('name="language" value="en"', menu)
        self.assertIn('<summary aria-label="Cuenta: Palomar Ana">', html)

    def test_anonymous_header_leads_with_signup_and_has_no_tab_bar(self):
        html = self.client.get(reverse("web:home")).content.decode()
        self.assertNotIn('class="tabbar"', html)
        self.assertNotIn("has-tabs", html)
        tools = html[html.index('<div class="tools">'):html.index("</header>")]
        self.assertLess(tools.index(reverse("web:login")), tools.index(reverse("web:signup")))
        self.assertEqual(links(html, "nav"), ["Ranking", "One loft", "Clubes"])
        # En el móvil el menú general va en la segunda fila, antes de Entrar y Crear cuenta.
        self.assertLess(tools.index('class="gmenu"'), tools.index(reverse("web:login")))

    def test_general_menu_lists_public_pages_for_visitors(self):
        html = self.client.get(reverse("web:home")).content.decode()
        menu = re.search(r'<nav class="gpanel".*?</nav>', html, re.S).group(0)
        for name, args in [("web:directory", ["one_loft"]), ("web:directory", ["club"]), ("web:ranking", []),
                           ("web:regions", []), ("web:verify_form", []), ("web:faq", []),
                           ("web:policy", ["organizers"])]:
            self.assertIn('href="%s"' % reverse(name, args=args), menu)
        # Buscar y Emparejar piden cuenta: a un visitante no se le ofrecen.
        self.assertNotIn(reverse("web:search"), menu)
        self.assertNotIn(reverse("web:pairing"), menu)

    def test_general_menu_for_accounts_and_current_page(self):
        self.login()
        html = self.client.get(reverse("web:directory", args=["club"])).content.decode()
        tools = html[html.index('<div class="tools">'):html.index("</header>")]
        self.assertLess(tools.index('class="gmenu"'), tools.index('class="btn cta"'))
        menu = re.search(r'<nav class="gpanel".*?</nav>', html, re.S).group(0)
        self.assertIn(reverse("web:search"), menu)
        self.assertIn(reverse("web:pairing"), menu)
        current = re.findall(r'<a href="([^"]+)" aria-current="page">', menu)
        self.assertEqual(current, [reverse("web:directory", args=["club"])])

    def test_general_menu_in_english(self):
        self.addCleanup(translation.activate, "es")
        html = self.client.get("/en/").content.decode()
        self.assertIn("<span class=\"gm-t\">Menu</span>", html)
        self.assertIn("One loft races by country, state and city", html)

    def test_menu_is_translated_to_english(self):
        self.addCleanup(translation.activate, "es")
        self.login()
        html = self.client.get("/en/cuenta/").content.decode()
        self.assertEqual(links(html, "tabbar"), ["My loft", "Search", "Upload", "Ranking", "Notices"])
        self.assertIn("Log out", html)


def links_href(html, css_class):
    block = re.search(r'<(?:nav|div) class="%s"[^>]*>(.*?)</(?:nav|div)>' % css_class, html, re.S).group(1)
    return re.findall(r'href="([^"]+)"', block)
