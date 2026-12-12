"""Páginas del directorio: filtro por país, estado y ciudad, ficha, menú, buscadores y lo que hace el organizador."""
import re
from datetime import date, timedelta

from django.contrib.auth import get_user
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import formats, timezone, translation

from accounts.models import User
from directory import services
from directory.models import Listing, ListingEvent
from directory import outreach
from directory.models import OutreachEmail, ResultsUpload
from directory.tests.test_directory import CSV, MEDIA, audited, make_listing, published
from legal.models import PolicyAcceptance
from notify.models import EmailJob

LOCMEM = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD = "paloma-mensajera-77"


def meta(html, name):
    return re.search(r'<meta name="%s" content="([^"]*)"' % name, html).group(1)


class DirectoryPagesTests(TestCase):
    def setUp(self):
        self.addCleanup(translation.activate, "es")  # las páginas /en/ dejan el inglés activado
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

    def test_banner_invites_missing_one_lofts_and_clubs(self):
        html = self.client.get("/one-loft/").content.decode()
        self.assertIn("¿Tu one loft no aparece en nuestro directorio?", html)
        self.assertIn("mailto:contact@loftproof.com?subject=", html)
        self.assertLess(html.index('class="dad"'), html.index('class="dlist"'))
        self.assertIn("¿Tu club no aparece en nuestro directorio?", self.client.get("/clubes/us/fl/").content.decode())
        self.assertIn("Is your one loft race missing from our directory?", self.client.get("/en/one-loft/").content.decode())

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


@override_settings(EMAIL_BACKEND=LOCMEM, MEDIA_ROOT=MEDIA)
class OrganizerTests(TestCase):
    def setUp(self):
        self.addCleanup(translation.activate, "es")
        cache.clear()
        self.listing = published()
        self.token = services.token_for(self.listing)
        self.base = f"/directorio/ficha/{self.token}/"

    def test_listing_without_email_gets_its_user_from_the_link(self):
        silent = published(slug="silent-race", name="Silent Race", contact_email="")
        self.assertIn("/directorio/ficha/", services.invitation_text(silent))
        base = f"/directorio/ficha/{services.token_for(silent)}/"
        page = self.client.get(base)
        self.assertContains(page, "Crea tu usuario")
        self.assertNotContains(page, "Enviarme el enlace")
        self.assertContains(self.client.post(base, {"email": "no-es-un-email"}), "Crea tu usuario")
        self.client.post(base, {"email": "Rex@Silent.example"})
        silent.refresh_from_db()
        user = User.objects.get(email="rex@silent.example")
        self.assertEqual((silent.contact_email, silent.account), ("rex@silent.example", user))
        self.assertIsNotNone(silent.notified_at)  # ya se le avisó por otro medio: no recibe la bienvenida
        self.assertEqual(mail.outbox[0].to, ["rex@silent.example"])
        self.assertIn("/directorio/cuenta/", mail.outbox[0].body)
        # Con el email puesto, el enlace ya no deja cambiarlo.
        self.client.post(base, {"email": "otro@example.com"})
        silent.refresh_from_db()
        self.assertEqual(silent.contact_email, "rex@silent.example")
        self.assertContains(self.client.get(base), "Enviarme el enlace")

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

    def test_panel_has_the_message_for_fanciers_with_the_invitation_link(self):
        user = services.ensure_account(self.listing)
        self.client.force_login(user)
        html = self.client.get(reverse("web:listing_edit", args=["sunshine-classic"])).content.decode()
        self.assertIn('id="pedigris"', html)
        self.assertIn(f"/cuenta/registro/?ref={user.referral_code}", html)
        self.assertIn("Antes de enviar tus pichones a Sunshine Classic", html)
        self.assertIn("Before you send your youngsters to Sunshine Classic", html)
        self.assertIn("js/copy", html)

    def test_public_listing_asks_fanciers_to_enter_pairs_before_sending(self):
        intake = timezone.localdate() + timedelta(days=20)
        Listing.objects.filter(pk=self.listing.pk).update(intake_from=intake)
        html = self.client.get("/one-loft/sunshine-classic/").content.decode()
        self.assertIn("¿Vas a enviar pichones a este derby?", html)
        self.assertIn("antes del %s." % formats.date_format(intake, "DATE_FORMAT"), html)
        self.assertIn(reverse("web:signup"), html)
        english = self.client.get("/en/one-loft/sunshine-classic/").content.decode()
        self.assertIn("Sending youngsters to this one loft race?", english)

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

    # ------------------------------------------------------------ bienvenida: usuario y contraseña
    def welcome_link(self):
        OutreachEmail.objects.filter(key="listed").update(active=True)
        outreach.send(self.listing, "listed")
        return re.search(r"https://loftproof\.com(/en/directorio/cuenta/\S+)", EmailJob.objects.get().text).group(1)

    def test_welcome_link_creates_the_password_accepts_the_rules_and_opens_the_listing(self):
        from django.core.management import call_command
        from io import StringIO

        call_command("cargar_politicas", stdout=StringIO())
        link = self.welcome_link()
        page = self.client.get(link)
        self.assertContains(page, "race@sunshine.example")
        self.assertContains(page, "/en/politicas/organizers/")
        bad = self.client.post(link, {"new_password1": PASSWORD, "new_password2": PASSWORD})  # sin aceptar las normas
        self.assertEqual(bad.status_code, 200)
        self.assertFalse(User.objects.get(email="race@sunshine.example").has_usable_password())
        done = self.client.post(link, {"new_password1": PASSWORD, "new_password2": PASSWORD, "accept": "on"})
        self.assertRedirects(done, "/en/cuenta/directorio/sunshine-classic/")
        user = User.objects.get(email="race@sunshine.example")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertTrue(user.email_verified)
        self.assertEqual(get_user(self.client), user)
        kinds = set(PolicyAcceptance.objects.filter(user=user).values_list("policy__kind", flat=True))
        self.assertEqual(kinds, {"terms", "privacy", "sources", "organizers"})
        # El enlace ya no sirve para cambiar la contraseña: es de un solo uso.
        self.client.logout()
        again = self.client.post(link, {"new_password1": "otra-clave-larga-99", "new_password2": "otra-clave-larga-99",
                                        "accept": "on"})
        self.assertEqual(again.status_code, 302)
        self.assertIn("/cuenta/entrar/", again.url)
        self.assertTrue(User.objects.get(pk=user.pk).check_password(PASSWORD))

    def test_welcome_link_expires_and_cannot_be_forged(self):
        link = self.welcome_link()
        self.assertEqual(self.client.get(link[:-6] + "abcde/").status_code, 404)
        with override_settings(DIRECTORY_PASSWORD_LINK_DAYS=0):
            import time

            time.sleep(1.1)
            response = self.client.get(link)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/en/directorio/ficha/"))

    def test_organizer_rules_are_not_asked_of_breeders(self):
        from django.core.management import call_command
        from io import StringIO

        from legal.services import pending_for

        call_command("cargar_politicas", stdout=StringIO())
        breeder = User.objects.create_user("ana@example.com", PASSWORD, name="Ana", loft_name="Loft Ana")
        self.assertEqual({p.kind for p in pending_for(breeder)}, {"terms", "privacy", "sources"})
        self.assertContains(self.client.get("/politicas/organizers/"), "Normas para one loft y clubes")

    # ------------------------------------------------------------ resultados
    def results_data(self, **changes):
        from django.core.files.uploadedfile import SimpleUploadedFile

        data = {"results": "1", "race_name": "Final 350", "race_date": "2026-10-10", "tier": "final",
                "distance": "350", "birds_sent": "400", "declare": "on", "release_point": "Valdosta, GA",
                "temperature": "72", "conditions": "Viento del norte, suelta a las 7:00",
                "file": SimpleUploadedFile("final.csv", CSV.encode(), content_type="text/csv")}
        data.update(changes)
        return data

    def test_organizer_uploads_results_from_the_panel(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_login(services.ensure_account(self.listing))
        edit = reverse("web:listing_edit", args=["sunshine-classic"])
        self.assertContains(self.client.get(edit), "Subir resultados")
        response = self.client.post(edit, self.results_data())
        self.assertRedirects(response, edit + "#resultados")
        upload = ResultsUpload.objects.get()
        self.assertEqual((upload.race_name, upload.rows, upload.status, float(upload.distance_km)),
                         ("Final 350", 3, "received", 563.3))
        self.assertEqual((upload.release_point, float(upload.temperature_c), upload.temperature),
                         ("Valdosta, GA", 22.2, "72 °F"))
        self.assertEqual(upload.conditions, "Viento del norte, suelta a las 7:00")
        page = self.client.get(edit).content.decode()
        self.assertIn("eres responsable de que sean correctos", page)
        self.assertIn("Valdosta, GA", page)
        self.assertIn("Final 350", page)
        self.assertIn("En revisión", page)
        self.assertEqual(Listing.objects.get(pk=self.listing.pk).perch_fee, 100)  # la ficha no cambia
        bad = [({"distance": "60"}, "100 millas"), ({"release_point": ""}, "Este campo es obligatorio"),
               ({"temperature": "400"}, "menor o igual"), ({"declare": ""}, "resultados oficiales"),
               ({"race_date": "2031-01-01"}, "todavía no se corrió"), ({"birds_sent": "2"}, "no pueden ser menos"),
               ({"file": SimpleUploadedFile("final.xls", b"x")}, "formato antiguo"),
               ({"file": SimpleUploadedFile("final.csv", b"hola;mundo\n1;2\n")}, "columna de anilla"),
               ({"file": SimpleUploadedFile("final.pdf", b"%PDF")}, "Excel (.xlsx) o CSV")]
        for change, message in bad:
            response = self.client.post(edit, self.results_data(**change))
            self.assertContains(response, message, msg_prefix=str(change))
        self.assertEqual(ResultsUpload.objects.count(), 1)

    def test_results_upload_is_only_for_the_organizer(self):
        other = User.objects.create_user("otro@example.com", PASSWORD, name="Otro", loft_name="Otro Loft")
        self.client.force_login(other)
        edit = reverse("web:listing_edit", args=["sunshine-classic"])
        self.assertEqual(self.client.post(edit, self.results_data()).status_code, 404)
        self.assertFalse(ResultsUpload.objects.exists())


@override_settings(MEDIA_ROOT=MEDIA)
class ResultsAdminTests(TestCase):
    def setUp(self):
        from directory import results

        self.listing = published()
        self.organizer = services.ensure_account(self.listing)
        self.upload = results.save_upload(
            self.listing, self.organizer, race_name="Final", race_date=date(2026, 10, 10), tier="final",
            distance_km=563.3, birds_sent=400, data=CSV.encode(), filename="final.csv", rows=3)
        self.admin = User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        self.base = reverse("admin:directory_resultsupload_changelist")

    def test_only_staff_download_the_file(self):
        url = reverse("admin:directory_results_file", args=[self.upload.pk])
        self.client.force_login(self.organizer)
        self.assertNotEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.admin)
        response = self.client.get(url)
        self.assertEqual(b"".join(response.streaming_content), CSV.encode())
        self.assertEqual(self.client.get(reverse("admin:directory_resultsupload_change", args=[self.upload.pk])).status_code, 200)

    def test_import_and_reject_from_the_panel(self):
        from directory import results
        from races.models import Race

        self.client.force_login(self.admin)
        other = results.save_upload(
            self.listing, self.organizer, race_name="Hot spot 1", race_date=date(2026, 9, 12), tier="hotspot",
            distance_km=320, birds_sent=500, data=CSV.encode(), filename="hs1.csv", rows=3)
        self.client.post(self.base, {"action": "reject_selected", "_selected_action": [other.pk]})
        self.assertEqual(ResultsUpload.objects.get(pk=other.pk).status, "received")  # sin motivo no se rechaza
        ResultsUpload.objects.filter(pk=other.pk).update(note="El archivo es de otra carrera.")
        self.client.post(self.base, {"action": "reject_selected", "_selected_action": [other.pk]})
        self.assertEqual(ResultsUpload.objects.get(pk=other.pk).status, "rejected")
        self.client.post(self.base, {"action": "import_selected", "_selected_action": [self.upload.pk]})
        self.assertEqual(ResultsUpload.objects.get(pk=self.upload.pk).status, "imported")
        self.assertEqual(Race.objects.get().organizer, "Sunshine Classic")
        self.assertTrue(Listing.objects.get(pk=self.listing.pk).partner)
        self.assertContains(self.client.get("/one-loft/sunshine-classic/"), "Partner: comparte sus resultados")
