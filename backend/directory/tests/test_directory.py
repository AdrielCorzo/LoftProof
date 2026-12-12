"""Directorio: auditar y publicar, correos a organizadores (desactivados por defecto), baja y eliminación."""
from datetime import date, timedelta
import tempfile
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import formats, timezone, translation

from accounts.models import User
from directory import outreach, services
from directory import results
from directory.models import Audit, Listing, OutreachEmail, ResultsUpload
from legal.models import PolicyVersion
from legal.services import accept
from notify.models import EmailJob
from pigeons.models import Region

LOCMEM = "django.core.mail.backends.locmem.EmailBackend"
MEDIA = tempfile.mkdtemp(prefix="loftproof-test-")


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
        from directory.listings import LISTINGS

        self.assertEqual(Listing.objects.count(), len(LISTINGS))
        public = set(Listing.objects.filter(status="published").values_list("slug", flat=True))
        self.assertEqual(public, {item["slug"] for item in LISTINGS if item["audit"]["complete"]})
        self.assertIn("who-dares-wins", public)
        self.assertNotIn("derby-costa-del-sol", public)
        dares = Listing.objects.get(slug="who-dares-wins")
        self.assertEqual((dares.audits.count(), dares.events.count(), str(dares.reviewed_at)), (1, 6, "2026-12-12"))
        falls = Listing.objects.get(slug="victoria-falls-world-challenge")
        self.assertEqual((falls.audits.count(), falls.events.count(), falls.notified_at), (1, 2, None))
        self.assertFalse(EmailJob.objects.exists())

    def test_loader_updates_its_own_same_day_audit_but_not_a_manual_one(self):
        from unittest import mock

        from directory import listings

        call_command("cargar_directorio", stdout=StringIO())
        usa = Listing.objects.get(slug="usa-pigeon-derby")
        self.assertEqual(usa.public_email, "usapigeonderby@yahoo.com")
        self.assertTrue(usa.latest_audit.contact_ok)
        edited = [dict(item, audit=dict(item["audit"], notes="Nota corregida.")) if item["slug"] == "usa-pigeon-derby"
                  else item for item in listings.LISTINGS]
        with mock.patch("directory.management.commands.cargar_directorio.LISTINGS", edited):
            call_command("cargar_directorio", stdout=StringIO())
        usa.refresh_from_db()
        self.assertEqual((usa.audits.count(), usa.latest_audit.notes), (1, "Nota corregida."))

        admin = User.objects.create_user(email="admin@loftproof.example", password="x")
        manual = usa.latest_audit
        manual.auditor, manual.notes = admin, "Revisada a mano."
        manual.save()
        call_command("cargar_directorio", stdout=StringIO())
        manual.refresh_from_db()
        self.assertEqual(manual.notes, "Revisada a mano.")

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
        self.assertEqual(list(OutreachEmail.objects.values_list("key", "active")), [("listed", False), ("pedigrees", False), ("results", False), ("yearly", False)])
        self.assertEqual(outreach.send(listing, "listed"), "el correo está desactivado")
        call_command("correos_directorio", stdout=StringIO())
        self.assertEqual(outreach.run(), {"listed": 0, "results": 0, "pedigrees": 0, "yearly": 0})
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
                         ("race@sunshine.example", "Sunshine Classic now has a listing and a user on LoftProof"))
        token = services.token_for(listing)
        self.assertIn("Your username is race@sunshine.example.", job.text)
        self.assertNotIn("password:", job.text.lower())  # nunca una contraseña escrita en el correo
        for path in (f"/en/directorio/cuenta/{services.setup_token(listing, user)}/",
                     f"/en/directorio/ficha/{token}/baja/", f"/en/directorio/ficha/{token}/eliminar/"):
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
        self.assertEqual(job.subject, "Sunshine Classic ya tiene su ficha y su usuario en LoftProof")
        self.assertIn("Tu usuario es race@sunshine.example.", job.text)
        self.assertIn("/directorio/cuenta/", job.text)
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
        self.assertEqual(outreach.run(), {"listed": 0, "results": 0, "pedigrees": 0, "yearly": 0})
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
        self.assertEqual(outreach.run(), {"listed": 0, "results": 0, "pedigrees": 0, "yearly": 1})
        self.assertEqual(outreach.run(), {"listed": 0, "results": 0, "pedigrees": 0, "yearly": 0})
        job = EmailJob.objects.get()
        self.assertEqual(job.subject, "Sunshine Classic: is your listing still right for the new season?")

    def test_results_invitation_two_weeks_after_the_welcome_and_only_once(self):
        activate("results")
        now = timezone.now()
        due = published(slug="due-race", contact_email="due@example.com", notified_at=now - timedelta(days=15))
        published(slug="new-race", contact_email="new@example.com", notified_at=now - timedelta(days=3))
        sharing = published(slug="sharing-race", contact_email="s@example.com", notified_at=now - timedelta(days=40))
        ResultsUpload.objects.create(listing=sharing, race_name="Final", race_date=date(2026, 10, 10),
                                     distance_km=563, birds_sent=300, original_name="f.csv", extension=".csv")
        self.assertEqual(list(outreach.due_results()), [due])
        self.assertEqual(outreach.run()["results"], 1)
        self.assertEqual(outreach.run()["results"], 0)
        job = EmailJob.objects.get()
        self.assertEqual(job.subject, "Sunshine Classic: upload your results and become a LoftProof Partner")
        self.assertIn("/en/directorio/cuenta/", job.text)  # todavía no tiene contraseña: el botón la crea

    def test_welcome_asks_for_the_fanciers_pedigrees(self):
        welcome = OutreachEmail.objects.get(key="listed")
        self.assertIn("Pide a tus participantes que suban a LoftProof sus parejas reproductoras", welcome.body_es)
        self.assertIn("Ask your fanciers to enter their breeding pairs and youngsters", welcome.body_en)
        self.assertLess(welcome.body_es.index("Pide a tus participantes"), welcome.body_es.index("Te pedimos actualizarla"))

    def test_pedigree_invitation_before_intake_once_a_season(self):
        activate("pedigrees")
        now, today = timezone.now(), timezone.localdate()
        due = published(slug="due-race", contact_email="due@example.com", notified_at=now - timedelta(days=20),
                        intake_from=today + timedelta(days=30))
        published(slug="far-race", contact_email="far@example.com", notified_at=now - timedelta(days=20),
                  intake_from=today + timedelta(days=200), country="ZZ")  # sin región: solo cuenta la recepción
        published(slug="new-race", contact_email="new@example.com", notified_at=now - timedelta(days=2),
                  intake_from=today + timedelta(days=30))  # bienvenida hace 2 días: espera
        published(slug="mailed-race", contact_email="mailed@example.com", notified_at=now - timedelta(days=60),
                  results_invited_at=now - timedelta(days=3), intake_from=today + timedelta(days=30))
        published(slug="silent-race", contact_email="silent@example.com", intake_from=today + timedelta(days=30))
        self.assertEqual(outreach.due_pedigrees(), [due])
        self.assertEqual(outreach.run()["pedigrees"], 1)
        self.assertEqual(outreach.run()["pedigrees"], 0)
        self.assertEqual(outreach.send(due, "pedigrees"), "ya recibió la invitación esta temporada")
        job = EmailJob.objects.get()
        with translation.override("en"):
            when = formats.date_format(today + timedelta(days=30), "DATE_FORMAT")
        self.assertEqual(job.subject, f"Sunshine Classic: every youngster's pedigree, before {when}")
        self.assertIn("every bird that flies in Sunshine Classic is on record with its real parents", job.text)
        self.assertIn("/en/directorio/cuenta/", job.text)  # sin contraseña: el botón la crea primero
        self.assertNotIn("{", job.text)
        # La temporada siguiente vuelve a tocar.
        due.refresh_from_db()
        Listing.objects.filter(pk=due.pk).update(pedigree_invited_at=now - timedelta(days=301))
        self.assertEqual(outreach.due_pedigrees(), [due])

    def test_pedigree_invitation_opens_the_panel_section_once_there_is_a_password(self):
        activate("pedigrees")
        listing = published(language="es", country="MX", region="JAL", city="Guadalajara",
                            notified_at=timezone.now() - timedelta(days=20),
                            intake_from=timezone.localdate() + timedelta(days=10))
        user = services.ensure_account(listing)
        user.set_password("paloma-mensajera-77")
        user.save()
        self.assertEqual(outreach.send(listing, "pedigrees"), "")
        job = EmailJob.objects.get()
        self.assertTrue(job.subject.startswith("Sunshine Classic: el pedigrí de cada pichón, antes del "))
        with translation.override("es"):
            edit = reverse("web:listing_edit", args=["sunshine-classic"])
        self.assertIn(f"https://loftproof.com{edit}#pedigris", job.text)

    def test_no_pedigree_invitation_without_a_date(self):
        activate("pedigrees")
        listing = published(country="ZZ", notified_at=timezone.now() - timedelta(days=20))
        self.assertEqual(outreach.send(listing, "pedigrees"),
                         "no hay fecha de recepción ni cierre de declaraciones en su país")
        self.assertEqual(outreach.due_pedigrees(), [])

    def test_yearly_reminder_waits_a_week_after_the_pedigree_invitation(self):
        activate("yearly")
        now = timezone.now()
        published(contact_email="due@example.com", notified_at=now - timedelta(days=340),
                  pedigree_invited_at=now - timedelta(days=2))
        self.assertEqual(list(outreach.due_yearly()), [])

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


CSV = "Pos;Band;Bird;Loft\n1;AU 26 ARPU 1001;Rayo;Loft Uno\n2;AU 26 ARPU 1002;;Loft Dos\n3;AU 26 ARPU 1003;Luna;Loft Uno\n"


def xlsx(rows):
    """Un .xlsx mínimo, como los que guarda Excel: textos en línea y números."""
    import zipfile
    from io import BytesIO

    def cell(ref, value):
        if isinstance(value, (int, float)):
            return f'<c r="{ref}"><v>{float(value)}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>'

    body = "".join(f'<row r="{r}">' + "".join(cell(f"{chr(65 + c)}{r}", v) for c, v in enumerate(row)) + "</row>"
                   for r, row in enumerate(rows, start=1))
    sheet = ('<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f"<sheetData>{body}</sheetData></worksheet>")
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return out.getvalue()


@override_settings(MEDIA_ROOT=MEDIA)
class ResultsTests(TestCase):
    def setUp(self):
        self.listing = published()
        self.user = services.ensure_account(self.listing)

    def upload(self, data=CSV.encode(), name="final.csv", miles=350):
        rows = results.read_rows(data, name)
        return results.save_upload(self.listing, self.user, race_name="Final", race_date=date(2026, 10, 10),
                                   tier="final", distance_km=round(miles * 1.609344, 1), birds_sent=400, data=data,
                                   filename=name, rows=len(rows))

    def test_reads_csv_and_excel_even_with_a_title_row(self):
        rows = results.read_rows(CSV.encode(), "final.csv")
        self.assertEqual([(r.rank, r.ring, r.loft) for r in rows][:2],
                         [(1, "AU 26 ARPU 1001", "Loft Uno"), (2, "AU 26 ARPU 1002", "Loft Dos")])
        book = xlsx([["Sunshine Classic · Final"], [], ["Position", "Band", "Loft"], [1, "AU 26 ARPU 1001", "Loft Uno"],
                     [2, "AU 26 ARPU 1002", "Loft Dos"]])
        rows = results.read_rows(book, "final.xlsx")
        self.assertEqual([(r.rank, r.ring) for r in rows], [(1, "AU 26 ARPU 1001"), (2, "AU 26 ARPU 1002")])

    def test_rejects_what_is_not_a_results_sheet(self):
        self.assertEqual(results.read_rows(b"hola;mundo\n1;2\n", "x.csv"), [])
        for data, name in ((b"MZ\x00\x00binario", "final.xlsx"), (b"\x00\x01\x02", "final.csv"),
                           (CSV.encode(), "final.exe"), (CSV.encode(), "final.xls")):
            with self.assertRaises(results.UnreadableFile):
                results.read_rows(data, name)

    def test_upload_waits_for_review_and_does_not_count(self):
        from races.models import Race

        upload = self.upload()
        self.assertEqual((upload.status, upload.rows, upload.extension), ("received", 3, ".csv"))
        self.assertFalse(Race.objects.exists())
        self.listing.refresh_from_db()
        self.assertFalse(self.listing.partner)
        self.assertEqual(EmailJob.objects.get().subject, "We received the results for Final")

    def test_import_creates_the_race_marks_partner_and_cannot_repeat(self):
        from pigeons.models import Pigeon
        from races.models import Race, Result

        upload = self.upload()
        race, stats = results.import_upload(upload)
        self.assertEqual((race.name, race.permission, race.field_size, race.country, race.tier),
                         ("Sunshine Classic · Final", "organizer", 400, "US", "final"))
        self.assertEqual((stats["results"], Result.objects.filter(race=race).count()), (3, 3))
        self.assertEqual(Pigeon.objects.filter(owner__isnull=True).count(), 3)  # sin reclamar
        upload.refresh_from_db()
        self.listing.refresh_from_db()
        self.assertEqual((upload.status, upload.race, self.listing.partner), ("imported", race, True))
        with self.assertRaises(services.DirectoryError):
            results.import_upload(upload)
        again = self.upload()
        with self.assertRaises(services.DirectoryError):  # la misma carrera subida dos veces
            results.import_upload(again)
        self.assertEqual(Race.objects.count(), 1)

    def test_reject_tells_the_organizer_why(self):
        upload = results.reject_upload(self.upload(), "Faltan las anillas de 40 palomas.")
        self.assertEqual((upload.status, upload.note), ("rejected", "Faltan las anillas de 40 palomas."))
        self.assertTrue(any("Faltan las anillas de 40 palomas." in j.text for j in EmailJob.objects.all()))

    def test_removing_the_listing_deletes_files_not_imported(self):
        upload = self.upload()
        path = upload.file.path
        services.remove(self.listing)
        import os

        self.assertFalse(os.path.exists(path))
        self.assertFalse(ResultsUpload.objects.exists())


class PedigreeDeadlineTests(TestCase):
    def setUp(self):
        self.us = Region.objects.get(code="us")
        self.today = date(2027, 3, 1)
        self.region_date = self.us.deadline(self.us.open_season(self.today))

    def test_one_loft_uses_the_first_intake_day_when_it_comes_first(self):
        listing = make_listing(intake_from=date(2027, 4, 15))
        deadline = services.pedigree_deadline(listing, self.today)
        self.assertEqual((deadline.date, deadline.kind), (date(2027, 4, 15), "intake"))

    def test_past_intake_and_clubs_use_the_country_deadline(self):
        for listing in (make_listing(intake_from=date(2027, 2, 1)),
                        make_listing("ocala-club", kind=Listing.Kind.CLUB, intake_from=date(2027, 4, 15))):
            deadline = services.pedigree_deadline(listing, self.today)
            self.assertEqual((deadline.date, deadline.kind, deadline.region), (self.region_date, "region", self.us))

    def test_unknown_country_without_intake_has_no_deadline(self):
        self.assertIsNone(services.pedigree_deadline(make_listing(country="ZZ"), self.today))

    def test_message_for_fanciers_carries_the_invitation_code_in_both_languages(self):
        listing = make_listing(intake_from=date(2027, 4, 15))
        user = services.ensure_account(listing)
        spanish, english = services.participants_texts(listing, self.today)
        self.assertIn("Antes de enviar tus pichones a Sunshine Classic", spanish)
        self.assertIn("antes del 15 de abril de 2027", spanish)
        self.assertTrue(spanish.endswith(f"https://loftproof.com/cuenta/registro/?ref={user.referral_code}"))
        self.assertIn("Before you send your youngsters to Sunshine Classic", english)
        self.assertIn("before April 15, 2027", english)
        self.assertTrue(english.endswith(f"https://loftproof.com/en/cuenta/registro/?ref={user.referral_code}"))
        club = make_listing("ocala-club", kind=Listing.Kind.CLUB, name="Ocala Club", country="ZZ",
                            contact_email="club@example.com")
        spanish, english = services.participants_texts(club, self.today)
        self.assertIn("Para la temporada de Ocala Club", spanish)
        self.assertIn("antes de la inscripción", spanish)
        self.assertTrue(english.endswith("https://loftproof.com/en/cuenta/registro/"))



class ListingRacesTests(TestCase):
    """Carreras de cada ficha, acceso gratis del Partner y contador de pedigríes."""

    def setUp(self):
        from pigeons.models import Pigeon
        from races.models import Race, Result

        self.listing = published(results_url="https://sunshine.example/results/")
        self.user = services.ensure_account(self.listing)
        self.sire = Pigeon.objects.create(ring="US-24-ARPU-1", sex="M")
        self.dam = Pigeon.objects.create(ring="US-24-ARPU-2", sex="H")
        self.winner = Pigeon.objects.create(ring="US-26-ARPU-10", sire=self.sire, dam=self.dam)
        self.orphan = Pigeon.objects.create(ring="US-26-ARPU-11")
        self.final = Race.objects.create(name="Sunshine Final", date=date(2026, 11, 1), country="US", tier="final",
                                         field_size=300, organizer="Sunshine Classic")
        self.page = Race.objects.create(name="Hot spot 1", date=date(2026, 10, 1), country="US", field_size=300,
                                        source_url="https://www.sunshine.example/results/hs1")
        self.other = Race.objects.create(name="Other Final", date=date(2026, 11, 2), country="US", field_size=300,
                                         organizer="Other Race", source_url="https://other.example/results/")
        Result.objects.create(race=self.final, pigeon=self.winner, rank=1)
        Result.objects.create(race=self.final, pigeon=self.orphan, rank=2)
        Result.objects.create(race=self.other, pigeon=self.sire, rank=1)

    def test_races_are_linked_by_organizer_or_results_page_only_once(self):
        from directory import races
        from directory.models import ListingRace

        self.assertEqual(races.link_all(), 2)
        self.assertEqual(races.link_all(), 0)
        self.assertEqual(set(ListingRace.objects.values_list("race__name", flat=True)),
                         {"Sunshine Final", "Hot spot 1"})

    def test_partner_sees_free_only_the_birds_of_its_races(self):
        from credits.services import is_free_for
        from directory import races

        races.link_all()
        self.assertFalse(is_free_for(self.user, self.winner))  # todavía no es Partner
        Listing.objects.filter(pk=self.listing.pk).update(partner=True)
        self.assertTrue(is_free_for(self.user, self.winner))
        self.assertFalse(is_free_for(self.user, self.sire))  # corrió en otro derby
        stranger = User.objects.create_user("otro@example.com", "paloma-mensajera-77", name="Otro")
        self.assertFalse(is_free_for(stranger, self.winner))

    def test_pedigree_stats_count_birds_with_both_parents(self):
        from django.core.cache import cache
        from directory import races

        cache.clear()
        self.assertIsNone(races.pedigree_stats(self.listing))
        races.link_all()
        cache.clear()
        self.assertEqual(races.pedigree_stats(self.listing),
                         {"total": 2, "with_parents": 1, "top": 2, "top_with_parents": 1, "percent": 50})

    def test_organizer_results_are_linked_on_import(self):
        from directory.models import ListingRace

        rows = results.read_rows(CSV.encode(), "final.csv")
        upload = results.save_upload(self.listing, self.user, race_name="Final", race_date=date(2026, 10, 10),
                                     tier="final", distance_km=563.3, birds_sent=400, data=CSV.encode(),
                                     filename="final.csv", rows=len(rows))
        race, _stats = results.import_upload(upload)
        self.assertEqual(ListingRace.objects.get(race=race).source, "upload")

    def test_removing_the_listing_unlinks_its_races(self):
        from directory import races
        from directory.models import ListingRace

        races.link_all()
        services.remove(self.listing)
        self.assertFalse(ListingRace.objects.exists())


@override_settings(EMAIL_BACKEND=LOCMEM)
class EntryListTests(TestCase):
    ENTRIES = "Band;Loft\nUS 26 ARPU 10;Loft Uno\nUS 26 ARPU 11;Loft Uno\nUS 26 ARPU 11;Loft Uno\nUS 26 ZZZ 99;Loft Dos\n"

    def setUp(self):
        from pigeons.models import Pigeon

        self.listing = published(intake_from=timezone.localdate() + timedelta(days=20))
        self.user = services.ensure_account(self.listing)
        self.owner = User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana",
                                              loft_name="Loft Uno")
        sire = Pigeon.objects.create(ring="US-24-ARPU-1", sex="M")
        dam = Pigeon.objects.create(ring="US-24-ARPU-2", sex="H")
        self.with_parents = Pigeon.objects.create(ring="US-26-ARPU-10", owner=self.owner, sire=sire, dam=dam)
        self.orphan = Pigeon.objects.create(ring="US-26-ARPU-11", owner=self.owner)

    def save(self):
        from directory import entries

        rows = results.read_rows(self.ENTRIES.encode(), "inscritos.csv")
        return entries.save_list(self.listing, self.user, 2027, rows, "inscritos.csv")

    def test_report_and_owner_notice_once_per_season(self):
        from directory import entries
        from pigeons.models import Pigeon

        entry_list = self.save()
        self.assertEqual((entry_list.rows, entry_list.owners_notified), (3, 1))
        report = entries.report(entry_list)
        self.assertEqual(report["counts"], {"parents": 1, "no_parents": 1, "missing": 1})
        self.assertEqual(report["percent"], 33)
        self.assertEqual(report["lofts"], [("Loft Dos", [("US 26 ZZZ 99", "missing")]),
                                           ("Loft Uno", [("US 26 ARPU 11", "no_parents")])])
        job = EmailJob.objects.get(to_email="ana@example.com")
        self.assertEqual(job.subject, "Sunshine Classic: declara los padres de tus palomas inscritas")
        self.assertIn("US-26-ARPU-11", job.text)
        self.assertNotIn("US-26-ARPU-10", job.text)
        # La misma temporada no se vuelve a avisar.
        self.assertEqual(self.save().owners_notified, 0)
        # Una paloma que llega después al registro aparece en el informe.
        Pigeon.objects.create(ring="US-26-ZZZ-99")
        self.assertEqual(entries.report(entry_list)["counts"], {"parents": 1, "no_parents": 2, "missing": 0})

    def test_removing_the_listing_deletes_its_entry_lists(self):
        from directory.models import Entry

        self.save()
        services.remove(self.listing)
        self.assertFalse(Entry.objects.exists())
