"""Páginas del directorio: filtro por país, estado y ciudad, ficha, menú, buscadores y lo que hace el organizador."""
import re
from datetime import date

from django.contrib.auth import get_user
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from directory import services
from directory.models import Listing, ListingEvent
from directory.tests.test_directory import audited, make_listing, published

LOCMEM = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD = "paloma-mensajera-77"


def meta(html, name):
    return re.search(r'<meta name="%s" content="([^"]*)"' % name, html).group(1)


class DirectoryPagesTests(TestCase):
    def setUp(self):
        self.ocala = published(prize_total=50000, prize_basis="entries", capacity=400,
                               summary_es="Derby de prueba en Florida.", fees_note_es="Paga 5 y envía 6.")
        ListingEvent.objects.create(listing=self.ocala, kind="final", date=date(2027, 10, 9), distance_km=563.3)
        self.miami = published(slug="miami-classic", name="Miami Classic", city="Miami")
        self.texas = published(slug="lone-star-race", name="Lone Star Race", region="TX", city="Waller")
        self.falls = published(slug="falls-race", name="Falls Race", country="ZW", region="Matabeleland North",
                               city="Victoria Falls", language="en")
        self.club = published(slug="ocala-club", name="Ocala Racing Pigeon Club", kind=Listing.Kind.CLUB,
                              perch_fee=None, activation_fee=None, affiliation="AU", combine="Central Florida Combine")
        self.draft = make_listing("draft-race", name="Draft Race")

    def names(self, url):
        html = self.client.get(url).content.decode()
        return re.findall(r'<h2><a href="[^"]+">([^<]+)</a></h2>', html)

    def test_root_lists_only_published_listings_of_that_kind(self):
        self.assertEqual(sorted(self.names("/one-loft/")), ["Falls Race", "Lone Star Race", "Miami Classic",
                                                           "Sunshine Classic"])
        self.assertEqual(self.names("/clubes/"), ["Ocala Racing Pigeon Club"])

    def test_country_state_and_city_narrow_the_list(self):
        self.assertEqual(sorted(self.names("/one-loft/us/")), ["Lone Star Race", "Miami Classic", "Sunshine Classic"])
        self.assertEqual(sorted(self.names("/one-loft/us/fl/")), ["Miami Classic", "Sunshine Classic"])
        self.assertEqual(self.names("/one-loft/us/fl/ocala/"), ["Sunshine Classic"])
        self.assertEqual(self.names("/one-loft/zw/matabeleland-north/victoria-falls/"), ["Falls Race"])
        html = self.client.get("/one-loft/us/fl/").content.decode()
        self.assertIn("<h1>Derbies one loft en Florida, Estados Unidos</h1>", html)
        self.assertIn('<option value="fl" selected>Florida (2)</option>', html)
        self.assertIn('<option value="ocala">Ocala (1)</option>', html)
        self.assertIn('<option value="tx">Texas (1)</option>', html)

    def test_places_without_listings_do_not_exist(self):
        for url in ("/one-loft/ca/", "/one-loft/us/ny/", "/one-loft/us/fl/tampa/", "/clubes/us/tx/",
                    "/one-loft/draft-race/", "/clubes/sunshine-classic/", "/one-loft/US/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_the_form_jumps_to_the_address_of_the_place(self):
        cases = {"?pais=us&estado=fl&ciudad=ocala": "/one-loft/us/fl/ocala/", "?pais=us&estado=fl": "/one-loft/us/fl/",
                 "?pais=us&estado=&ciudad=": "/one-loft/us/", "?pais=": "/one-loft/",
                 "?pais=us&estado=tx&ciudad=ocala": "/one-loft/us/tx/",  # la ciudad era del estado anterior
                 "?pais=zz": "/one-loft/", "?pais=%3Cscript%3E": "/one-loft/"}
        for query, target in cases.items():
            response = self.client.get("/one-loft/" + query)
            self.assertRedirects(response, target, fetch_redirect_response=False, msg_prefix=query)
        self.assertRedirects(self.client.get("/en/clubes/?pais=us&estado=fl"), "/en/clubes/us/fl/",
                             fetch_redirect_response=False)

    def test_listing_page_shows_costs_calendar_and_review(self):
        html = self.client.get("/one-loft/sunshine-classic/").content.decode()
        for text in ("<h1>Sunshine Classic</h1>", "Ocala, Florida, Estados Unidos", "Percha por paloma (perch fee)",
                     "$100", "Se paga después de la carrera de activación", "$250", "Total por paloma activada", "$350",
                     "$50,000", "Según las palomas inscritas", "350 mi (563 km)", "Paga 5 y envía 6.",
                     "Revisada por LoftProof el", "https://sunshine.example/rules", "confírmalos siempre con el organizador"):
            self.assertIn(text, html)
        self.assertNotIn("race@sunshine.example", html)  # el email de contacto es privado
        self.assertNotIn("Partner", html)

    def test_club_page_and_partner_badge(self):
        Listing.objects.filter(pk=self.club.pk).update(partner=True)
        html = self.client.get("/clubes/ocala-club/").content.decode()
        for text in ("Club de palomas mensajeras", "Central Florida Combine", "Partner: comparte sus resultados"):
            self.assertIn(text, html)
        self.assertNotIn("Percha", html)

    def test_english_pages(self):
        html = self.client.get("/en/one-loft/us/fl/").content.decode()
        self.assertIn("<h1>One loft races in Florida, United States</h1>", html)
        html = self.client.get("/en/one-loft/sunshine-classic/").content.decode()
        for text in ("Perch fee per bird", "Paid after the activation race", "Reviewed by LoftProof on"):
            self.assertIn(text, html)

    def test_menu_and_footer_link_both_directories(self):
        html = self.client.get(reverse("web:home")).content.decode()
        nav = re.search(r'<nav class="nav".*?</nav>', html, re.S).group(0)
        foot = html[html.index('<footer class="foot">'):]
        for block in (nav, foot):
            self.assertIn('href="/one-loft/"', block)
            self.assertIn('href="/clubes/"', block)
        user = User.objects.create_user("ana@example.com", PASSWORD, name="Ana", loft_name="Loft Ana")
        self.client.force_login(user)
        html = self.client.get("/one-loft/").content.decode()
        menu = re.search(r'<div class="menu">.*?</details>', html, re.S).group(0)
        self.assertIn('<a href="/one-loft/" aria-current="page">One loft</a>', menu)
        self.assertIn('<a href="/clubes/">Clubes</a>', menu)

    def test_directory_is_indexable_but_filters_and_organizer_pages_are_not(self):
        for url in ("/one-loft/", "/one-loft/us/fl/", "/clubes/", "/one-loft/sunshine-classic/", "/en/clubes/ocala-club/"):
            response = self.client.get(url)
            html = response.content.decode()
            self.assertTrue(meta(html, "robots").startswith("index,follow"), url)
            self.assertNotIn("X-Robots-Tag", response.headers, url)
            self.assertIn('<link rel="canonical" href="http://testserver%s">' % url, html)
            self.assertIn('application/ld+json', html)
        token = services.token_for(self.ocala)
        for url in ("/one-loft/?p=1", f"/directorio/ficha/{token}/", f"/directorio/ficha/{token}/baja/",
                    f"/directorio/ficha/{token}/eliminar/"):
            response = self.client.get(url)
            self.assertIn("noindex", response.headers["X-Robots-Tag"], url)
        self.assertIn("Disallow: /directorio/", self.client.get("/robots.txt").content.decode())

    def test_sitemap_lists_places_and_published_listings(self):
        cache.clear()
        body = self.client.get("/sitemap-directorio.xml").content.decode()
        for path in ("/one-loft/", "/one-loft/us/", "/one-loft/us/fl/", "/one-loft/us/fl/ocala/",
                     "/one-loft/sunshine-classic/", "/en/one-loft/sunshine-classic/", "/clubes/", "/clubes/ocala-club/"):
            self.assertIn(f"<loc>http://testserver{path}</loc>", body)
        self.assertNotIn("draft-race", body)
        self.assertIn("sitemap-directorio.xml", self.client.get("/sitemap.xml").content.decode())


@override_settings(EMAIL_BACKEND=LOCMEM)
class OrganizerTests(TestCase):
    def setUp(self):
        cache.clear()
        self.listing = published()
        self.token = services.token_for(self.listing)
        self.base = f"/directorio/ficha/{self.token}/"

    def test_bad_token_is_not_found(self):
        for url in ("/directorio/ficha/nada/", "/directorio/ficha/nada/baja/", "/directorio/ficha/nada/eliminar/"):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post("/directorio/ficha/nada/acceso/").status_code, 404)

    def test_access_link_goes_only_to_the_contact_email_and_sets_the_password(self):
        self.assertEqual(self.client.get(self.base + "acceso/").status_code, 405)
        response = self.client.post(self.base + "acceso/", follow=True)
        self.assertContains(response, "r•••@sunshine.example")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["race@sunshine.example"])
        self.assertEqual(message.subject, "Choose your password to manage the Sunshine Classic listing")
        link = re.search(r"https://loftproof\.com(/en/cuenta/restablecer/\S+)", message.body).group(1)
        page = self.client.get(link, follow=True)
        self.client.post(page.redirect_chain[-1][0], {"new_password1": PASSWORD, "new_password2": PASSWORD})
        user = User.objects.get(email="race@sunshine.example")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertTrue(self.client.login(email="race@sunshine.example", password=PASSWORD))
        self.assertContains(self.client.get(reverse("web:dashboard")), "/cuenta/directorio/sunshine-classic/")

    @override_settings(DIRECTORY_ACCESS_EMAILS_PER_HOUR=2)
    def test_access_emails_are_limited(self):
        for _attempt in range(4):
            self.client.post(self.base + "acceso/")
        self.assertEqual(len(mail.outbox), 2)

    def test_opt_out_needs_a_click_on_the_page(self):
        self.client.get(self.base + "baja/")  # un antivirus que abre el enlace no da de baja a nadie
        self.listing.refresh_from_db()
        self.assertFalse(self.listing.email_opt_out)
        self.assertContains(self.client.post(self.base + "baja/"), "no te escribimos más")
        self.listing.refresh_from_db()
        self.assertEqual((self.listing.email_opt_out, self.listing.status), (True, "published"))

    def test_remove_deletes_listing_and_user_and_logs_out(self):
        user = services.ensure_account(self.listing)
        self.client.force_login(user)
        self.client.get(self.base + "eliminar/")
        self.assertEqual(Listing.objects.get(pk=self.listing.pk).status, "published")
        response = self.client.post(self.base + "eliminar/")
        self.assertContains(response, "Sunshine Classic ya no aparece en el directorio")
        self.assertContains(response, "También borramos el usuario")
        self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertFalse(get_user(self.client).is_authenticated)
        self.assertEqual(self.client.get("/one-loft/sunshine-classic/").status_code, 404)
        self.assertContains(self.client.get(self.base), "ya no está en el directorio")
        self.assertEqual(self.client.post(self.base + "acceso/").status_code, 404)

    def test_only_the_organizer_edits_the_listing(self):
        edit = reverse("web:listing_edit", args=["sunshine-classic"])
        self.assertEqual(self.client.get(edit).status_code, 302)
        other = User.objects.create_user("otro@example.com", PASSWORD, name="Otro", loft_name="Otro Loft")
        self.client.force_login(other)
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.client.post(edit, {"perch_fee": "1"}).status_code, 404)

    def form_data(self, **changes):
        data = {"season": 2027, "currency": "USD", "perch_fee": "100.00", "activation_fee": "250.00",
                "website": "https://sunshine.example/", "prize_basis": "",
                "events-TOTAL_FORMS": "3", "events-INITIAL_FORMS": "0", "events-MIN_NUM_FORMS": "0",
                "events-MAX_NUM_FORMS": "40", "events-0-kind": "race", "events-1-kind": "race", "events-2-kind": "race"}
        data.update(changes)
        return data

    def test_organizer_updates_fees_and_calendar(self):
        self.client.force_login(services.ensure_account(self.listing))
        edit = reverse("web:listing_edit", args=["sunshine-classic"])
        self.assertContains(self.client.get(edit), "Distancia (millas)")
        response = self.client.post(edit, self.form_data(**{
            "perch_fee": "125", "fees_note": "Paga 5 y envía 6.", "capacity": "500",
            "events-0-kind": "final", "events-0-date": "2027-10-16", "events-0-distance": "350"}))
        self.assertRedirects(response, edit)
        listing = Listing.objects.get(pk=self.listing.pk)
        self.assertEqual((listing.perch_fee, listing.capacity, listing.fees_note_es), (125, 500, "Paga 5 y envía 6."))
        self.assertTrue(listing.needs_review)
        self.assertIsNotNone(listing.confirmed_at)
        event = listing.events.get()
        self.assertEqual((event.kind, event.date, float(event.distance_km)), ("final", date(2027, 10, 16), 563.3))
        html = self.client.get("/one-loft/sunshine-classic/").content.decode()
        self.assertIn("$125", html)
        self.assertIn("Confirmada por el organizador el", html)

    def test_bad_values_are_rejected_and_confirm_changes_nothing(self):
        self.client.force_login(services.ensure_account(self.listing))
        edit = reverse("web:listing_edit", args=["sunshine-classic"])
        response = self.client.post(edit, self.form_data(perch_fee="-5", season="1990"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Listing.objects.get(pk=self.listing.pk).perch_fee, 100)
        self.client.post(edit, {"confirm": "1"})
        listing = Listing.objects.get(pk=self.listing.pk)
        self.assertIsNotNone(listing.confirmed_at)
        self.assertFalse(listing.needs_review)
