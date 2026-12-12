"""Directorio: auditar y publicar, correos a organizadores (desactivados por defecto), baja y eliminación."""
from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from directory import outreach, services
from directory.models import Audit, Listing, OutreachEmail
from legal.models import PolicyVersion
from legal.services import accept
from notify.models import EmailJob

LOCMEM = "django.core.mail.backends.locmem.EmailBackend"


def make_listing(slug="sunshine-classic", kind=Listing.Kind.ONE_LOFT, **extra):
    data = {"name": "Sunshine Classic", "country": "US", "region": "fl", "city": "Ocala", "season": 2027,
            "website": "https://sunshine.example/", "perch_fee": 100, "activation_fee": 250,
            "contact_email": "Race@Sunshine.example", "language": "en"}
    data.update(extra)
    return Listing.objects.create(kind=kind, slug=slug, **data)


def audited(listing, **checks):
    base = {"site_ok": True, "place_ok": True, "contact_ok": True, "fees_ok": True}
    base.update(checks)
    return services.record_audit(listing, sources="https://sunshine.example/rules", **base)


def published(**extra):
    listing = make_listing(**extra)
    audited(listing)
    return services.publish(listing)


def activate(key):
    OutreachEmail.objects.filter(key=key).update(active=True)


class PublishTests(TestCase):
    def test_place_is_normalized(self):
        listing = make_listing()
        self.assertEqual((listing.region, listing.region_slug, listing.city_slug), ("FL", "fl", "ocala"))
        self.assertEqual(listing.place, "Ocala, Florida, Estados Unidos")
        self.assertEqual(listing.contact_email, "race@sunshine.example")

    def test_needs_a_complete_audit(self):
        listing = make_listing()
        with self.assertRaises(services.DirectoryError):
            services.publish(listing)
        services.record_audit(listing, sources="https://sunshine.example/", result=Audit.Result.INCOMPLETE,
                              site_ok=True)
        with self.assertRaises(services.DirectoryError):
            services.publish(listing)
        audited(listing)
        services.publish(listing)
        listing.refresh_from_db()
        self.assertEqual((listing.status, listing.reviewed_at), ("published", timezone.localdate()))

    def test_one_loft_audit_is_not_complete_without_fees(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            audited(make_listing(), fees_ok=False)
        audited(make_listing("ocala-club", kind=Listing.Kind.CLUB), fees_ok=False)  # un club no publica costos

    def test_loader_publishes_only_complete_listings_and_can_run_twice(self):
        call_command("cargar_directorio", stdout=StringIO())
        call_command("cargar_directorio", stdout=StringIO())
        self.assertEqual(Listing.objects.count(), 5)
        public = set(Listing.objects.filter(status="published").values_list("slug", flat=True))
        self.assertEqual(public, {"victoria-falls-world-challenge", "california-challenge-race"})
        falls = Listing.objects.get(slug="victoria-falls-world-challenge")
        self.assertEqual((falls.audits.count(), falls.events.count(), falls.notified_at), (1, 2, None))
        self.assertFalse(EmailJob.objects.exists())

    def test_loader_respects_organizer_changes_and_removals(self):
        call_command("cargar_directorio", stdout=StringIO())
        falls = Listing.objects.get(slug="victoria-falls-world-challenge")
        falls.perch_fee, falls.confirmed_at = 90, timezone.now()
        falls.save()
        services.remove(Listing.objects.get(slug="california-challenge-race"))
        call_command("cargar_directorio", stdout=StringIO())
        falls.refresh_from_db()
        self.assertEqual(falls.perch_fee, 90)
        self.assertEqual(Listing.objects.get(slug="california-challenge-race").status, "removed")


@override_settings(EMAIL_BACKEND=LOCMEM)
class OutreachTests(TestCase):
    def test_emails_start_inactive_and_nothing_is_sent(self):
        listing = published()
        self.assertEqual(list(OutreachEmail.objects.values_list("key", "active")), [("listed", False), ("yearly", False)])
        self.assertEqual(outreach.send(listing, "listed"), "el correo está desactivado")
        call_command("correos_directorio", stdout=StringIO())
        self.assertEqual(outreach.run(), {"listed": 0, "yearly": 0})
        self.assertFalse(EmailJob.objects.exists())
        self.assertFalse(User.objects.filter(email="race@sunshine.example").exists())

    def test_listed_notice_creates_the_user_and_carries_both_exits(self):
        listing = published()
        activate("listed")
        self.assertEqual(outreach.send(listing, "listed"), "")
        listing.refresh_from_db()
        user = User.objects.get(email="race@sunshine.example")
        self.assertEqual((listing.account, listing.account_created, user.role), (user, True, "organizer"))
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.marketing_opt_in)
        job = EmailJob.objects.get()
        self.assertEqual((job.to_email, job.subject),
                         ("race@sunshine.example", "Sunshine Classic is now listed in the LoftProof directory"))
        token = services.token_for(listing)
        for path in (f"/en/directorio/ficha/{token}/", f"/en/directorio/ficha/{token}/baja/",
                     f"/en/directorio/ficha/{token}/eliminar/"):
            self.assertIn("https://loftproof.com" + path, job.text)
            self.assertIn("https://loftproof.com" + path, job.html)
        self.assertIn("Stop receiving emails about this listing", job.html)
        self.assertIn("Delete my listing and my LoftProof user", job.html)
        self.assertIn("is listed in the LoftProof directory and this is its public contact email", job.text)
        self.assertEqual(job.unsubscribe_url, f"https://loftproof.com/en/directorio/ficha/{token}/baja/")
        self.assertNotIn("{", job.text)
        # No se repite.
        self.assertEqual(outreach.send(listing, "listed"), "ya recibió el aviso")
        self.assertEqual(EmailJob.objects.count(), 1)

    def test_spanish_organizer_gets_spanish(self):
        listing = published(language="es", country="MX", region="JAL", city="Guadalajara")
        activate("listed")
        outreach.send(listing, "listed")
        job = EmailJob.objects.get()
        self.assertEqual(job.subject, "Sunshine Classic ya tiene su ficha en el directorio de LoftProof")
        self.assertIn("/directorio/ficha/", job.text)
        self.assertNotIn("/en/directorio/", job.text)
        self.assertIn("No recibir más correos sobre esta ficha", job.html)

    def test_never_writes_to_drafts_opt_outs_or_listings_without_email(self):
        activate("listed")
        draft = make_listing("draft-race")
        opted = published(slug="opted-race", contact_email="a@example.com", email_opt_out=True)
        silent = published(slug="silent-race", contact_email="")
        self.assertEqual(outreach.send(draft, "listed"), "la ficha no está publicada")
        self.assertEqual(outreach.send(opted, "listed"), "pidió no recibir correos")
        self.assertEqual(outreach.send(silent, "listed"), "no tiene email de contacto")
        self.assertEqual(outreach.run(), {"listed": 0, "yearly": 0})
        self.assertFalse(EmailJob.objects.exists())

    @override_settings(DIRECTORY_EMAILS_PER_RUN=2)
    def test_daily_run_is_capped(self):
        activate("listed")
        for n in range(4):
            published(slug=f"race-{n}", contact_email=f"race{n}@example.com")
        self.assertEqual(outreach.run()["listed"], 2)
        self.assertEqual(outreach.run()["listed"], 2)
        self.assertEqual(outreach.run()["listed"], 0)
        self.assertEqual(EmailJob.objects.count(), 4)

    def test_yearly_reminder_once_a_season_and_not_after_a_fresh_update(self):
        activate("yearly")
        now = timezone.now()
        due = published(slug="due-race", contact_email="due@example.com", notified_at=now - timedelta(days=340))
        published(slug="recent-race", contact_email="recent@example.com", notified_at=now - timedelta(days=100))
        published(slug="fresh-race", contact_email="fresh@example.com", notified_at=now - timedelta(days=400),
                  confirmed_at=now - timedelta(days=10))
        published(slug="new-race", contact_email="new@example.com")  # aún sin el primer aviso
        self.assertEqual(list(outreach.due_yearly()), [due])
        self.assertEqual(outreach.run(), {"listed": 0, "yearly": 1})
        self.assertEqual(outreach.run(), {"listed": 0, "yearly": 0})
        job = EmailJob.objects.get()
        self.assertEqual(job.subject, "Sunshine Classic: is your listing still right for the new season?")

    def test_admin_test_email_does_not_touch_any_listing(self):
        listing = published()
        tpl = OutreachEmail.objects.get(key="listed")
        self.assertTrue(outreach.send_test(tpl, "admin@example.com", "es"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("[PRUEBA]", mail.outbox[0].subject)
        self.assertNotIn(services.token_for(listing), mail.outbox[0].body)
        listing.refresh_from_db()
        self.assertIsNone(listing.notified_at)

    @override_settings(MAIL_POSTAL_ADDRESS="PO Box 1, Miami, FL 33101")
    def test_postal_address_goes_in_the_footer_when_set(self):
        listing = published()
        activate("listed")
        outreach.send(listing, "listed")
        job = EmailJob.objects.get()
        self.assertIn("PO Box 1, Miami, FL 33101", job.text)
        self.assertIn("PO Box 1, Miami, FL 33101", job.html)


class RemovalTests(TestCase):
    def test_opt_out_keeps_the_listing(self):
        listing = services.opt_out(published())
        listing.refresh_from_db()
        self.assertEqual((listing.status, listing.email_opt_out), ("published", True))

    def test_remove_wipes_the_listing_and_the_user_the_directory_created(self):
        listing = published()
        user = services.ensure_account(listing)
        self.assertEqual(services.remove(listing), "deleted")
        listing.refresh_from_db()
        self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertEqual((listing.status, listing.name, listing.website), ("removed", "Sunshine Classic",
                                                                          "https://sunshine.example/"))
        self.assertEqual((listing.contact_email, listing.city, listing.perch_fee, listing.account), ("", "", None, None))
        self.assertTrue(listing.email_opt_out)
        self.assertFalse(listing.audits.exists())
        with self.assertRaises(services.DirectoryError):
            services.publish(listing)
        self.assertEqual(services.remove(listing), "none")

    def test_remove_closes_the_user_when_it_cannot_be_deleted(self):
        listing = published()
        user = services.ensure_account(listing)
        call_command("cargar_politicas", stdout=StringIO())
        accept(user, PolicyVersion.current("terms"))
        self.assertEqual(services.remove(listing), "closed")
        user.refresh_from_db()
        self.assertEqual((user.is_active, user.status, user.name), (False, "closed", ""))
        self.assertNotIn("sunshine", user.email)

    def test_remove_keeps_an_account_that_is_also_a_breeder(self):
        breeder = User.objects.create_user("race@sunshine.example", "paloma-mensajera-77", name="Ana",
                                           loft_name="Loft Ana", credits=5)
        listing = published()
        self.assertEqual(services.ensure_account(listing), breeder)
        self.assertEqual(services.remove(listing), "kept")
        breeder.refresh_from_db()
        self.assertTrue(breeder.is_active)

    def test_tokens(self):
        listing = published()
        token = services.token_for(listing)
        self.assertEqual(services.listing_from_token(token), listing)
        self.assertIsNone(services.listing_from_token(token + "x"))
        self.assertIsNone(services.listing_from_token("nada"))
