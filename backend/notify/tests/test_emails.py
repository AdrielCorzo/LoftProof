"""Correos automáticos: que cada situación envíe el suyo, en el idioma guardado de la cuenta."""
from datetime import date
import re

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from accounts.models import User
from credits.models import CreditTransaction, Purchase
from credits.payments import fulfill
from legal.models import PolicyVersion
from legal.services import accept
from notify import emails
from notify.models import EmailJob, Notification
from notify.services import email_user, localized, notify, send_pending
from pedigrees import cases
from pedigrees.models import Dispute, PedigreeUpload
from pedigrees.services import save_upload
from pigeons.models import Pigeon

LOCMEM = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD = "paloma-mensajera-77"
SITE = "https://loftproof.com"


def make_user(email, loft, **extra):
    user = User.objects.create_user(email, PASSWORD, name=loft, loft_name=loft, email_verified=True, **extra)
    for kind in PolicyVersion.Kind.values:
        accept(user, PolicyVersion.current(kind))
    return user


def job_for(user, contains=""):
    jobs = EmailJob.objects.filter(user=user).order_by("id")
    return next(j for j in jobs if contains in j.subject)


CATALOG = [
    emails.activation, lambda: emails.welcome(5), emails.welcome, emails.password_reset, emails.password_changed,
    lambda: emails.organizer_access("Sunshine Classic"),
    lambda: emails.results_received("Final", 300), lambda: emails.results_imported("Final", 300),
    lambda: emails.results_rejected("Final", "Faltan anillas."),
    lambda: emails.account_in_review("images"), lambda: emails.account_in_review("conflicts", 3),
    emails.account_in_review, emails.account_suspended, emails.account_reactivated, emails.uploads_paused,
    lambda: emails.credits_added(10, 15), lambda: emails.credits_added(1, 1), lambda: emails.credits_removed(4, 6),
    lambda: emails.purchase_paid(10, "$10.00", 12), lambda: emails.referral(3, "Corzo Loft"),
    lambda: emails.claim_approved("AU 25 000 Corzo Loft"), lambda: emails.claim_rejected("AU 24 426"),
    lambda: emails.case_opened("AU 25 100", "AU 22 7", True), lambda: emails.case_opened("AU 25 100", "AU 22 7", False),
    lambda: emails.case_opened("AU 25 100", "AU 22 7", True, doubtful_ring=True),
    lambda: emails.case_opened("AU 25 100", "AU 22 7", False, doubtful_ring=True),
    lambda: emails.case_message("AU 25 100"), lambda: emails.case_dna("AU 25 100", "Loft Ana"),
    lambda: emails.case_no_agreement("AU 25 100", "Loft Ana"), lambda: emails.case_escalated("AU 25 100"),
    *[lambda o=outcome, s=sire: emails.case_closed("AU 25 100", "AU 22 7", o, s)
      for outcome in Dispute.Outcome.values for sire in (True, False)],
    lambda: emails.deadline_weekly("Puerto Rico", "1 de agosto de 2027", 21),
    lambda: emails.deadline_weekly("Puerto Rico", "1 de agosto de 2027", 1),
    lambda: emails.deadline_last("Puerto Rico", "1 de agosto de 2027"),
    lambda: emails.deadline_one_week("Puerto Rico", "1 de agosto de 2027"),
    lambda: emails.entry_without_parents("Sunshine Classic", "AU 26 ARPU 11", 3, date(2027, 4, 15)),
]


class CatalogTests(TestCase):
    def test_every_email_exists_in_both_languages(self):
        for make in CATALOG:
            with translation.override("es"):
                es = make()
            with translation.override("en"):
                en = make()
            for part_es, part_en in zip(es, en):
                self.assertNotEqual(part_es, part_en)
                for text in (part_es, part_en):
                    self.assertNotIn("%(", text)
            self.assertLessEqual(len(es[0]), 70, es[0])  # asuntos que se leen enteros en el teléfono
            self.assertLessEqual(len(en[0]), 70, en[0])
        with translation.override("en"):
            self.assertEqual(emails.credits_added(1, 1)[0], "1 credit added to your LoftProof account")
            self.assertEqual(str(emails.BUTTON_CASE), "Open the case")

    def test_links_follow_the_account_language(self):
        self.assertEqual(localized("/caso/5/", "en"), "/en/caso/5/")
        self.assertEqual(localized("/en/caso/5/", "es"), "/caso/5/")
        self.assertEqual(localized("/cuenta/creditos/", "es"), "/cuenta/creditos/")
        self.assertEqual(localized("https://example.com/x", "en"), "https://example.com/x")


@override_settings(EMAIL_BACKEND=LOCMEM, SITE_URL=SITE, SIGNUP_OPEN=True)
class AccountEmailTests(TestCase):
    def setUp(self):
        self.addCleanup(translation.activate, "es")
        cache.clear()
        call_command("cargar_politicas", verbosity=0)

    def signup(self, prefix="", email="ana@example.com", **headers):
        return self.client.post(prefix + "/cuenta/registro/", {
            "name": "Ana", "loft_name": "Loft Ana", "email": email, "country": "CU", "role": "breeder",
            "password1": PASSWORD, "password2": PASSWORD, "accept": "on"}, **headers)

    @override_settings(EMAIL_VERIFICATION_REQUIRED=False)
    def test_signup_sends_welcome_in_the_language_of_the_page(self):
        self.signup()
        ana = User.objects.get(email="ana@example.com")
        welcome = job_for(ana)
        self.assertEqual((ana.language, welcome.subject), ("es", "Tu palomar ya está en LoftProof"))
        self.assertIn("Hola, Loft Ana:", welcome.text)
        self.assertIn("5 créditos", welcome.text)
        self.assertIn(f"{SITE}/cuenta/", welcome.text)
        self.client.logout()
        self.signup("/en", "bob@example.com")
        bob = User.objects.get(email="bob@example.com")
        welcome = job_for(bob)
        self.assertEqual((bob.language, welcome.subject), ("en", "Your loft is now on LoftProof"))
        self.assertIn("Hi Loft Ana,", welcome.text)
        self.assertIn(f"{SITE}/en/cuenta/", welcome.text)
        self.assertIn('<html lang="en">', welcome.html)
        self.assertIn("You are receiving this email because you have a LoftProof account.", welcome.html)
        self.assertEqual(EmailJob.objects.count(), 2)

    @override_settings(EMAIL_VERIFICATION_REQUIRED=True)
    def test_activation_first_and_welcome_after_confirming(self):
        self.signup("/en")
        ana = User.objects.get(email="ana@example.com")
        self.assertEqual(len(mail.outbox), 1)
        activation = mail.outbox[0]
        self.assertEqual(activation.subject, "Confirm your email to activate your loft")
        self.assertFalse(EmailJob.objects.exists())
        link = re.search(re.escape(SITE) + r"(/en/cuenta/activar/\S+)", activation.body).group(1)
        self.client.get(link)
        self.client.get(link)  # abrir el enlace dos veces no repite la bienvenida
        self.assertEqual([j.subject for j in EmailJob.objects.filter(user=ana)], ["Your loft is now on LoftProof"])

    def test_password_emails_use_the_saved_language_not_the_browser(self):
        bob = make_user("bob@example.com", "Bob Loft", language="en")
        self.client.post(reverse("web:password_reset"), {"email": "bob@example.com"})  # pedido desde la web en español
        reset = mail.outbox[0]
        self.assertEqual(reset.subject, "Reset your LoftProof password")
        self.assertIn("expires in 2 hours", reset.body)
        link = re.search(re.escape(SITE) + r"(/en/cuenta/restablecer/\S+)", reset.body).group(1)
        page = self.client.get(link, follow=True)
        self.client.post(page.redirect_chain[-1][0], {"new_password1": "otra-clave-larga-99",
                                                       "new_password2": "otra-clave-larga-99"})
        bob.refresh_from_db()
        self.assertTrue(bob.check_password("otra-clave-larga-99"))
        changed = job_for(bob, "password was changed")
        self.assertIn("contact@", changed.text)
        self.assertFalse(Notification.objects.filter(user=bob).exists())

    def test_admin_status_changes_reach_the_account(self):
        admin = User.objects.create_superuser("adm@x.com", "clave-admin-12345", name="Admin")
        ana = make_user("ana@example.com", "Loft Ana")
        self.client.force_login(admin)
        url = reverse("admin:accounts_user_changelist")
        for action, subject in (("suspend", "Tu cuenta de LoftProof está suspendida"),
                                ("send_to_review", "Tu cuenta está en revisión"),
                                ("reactivate", "Tu cuenta vuelve a estar activa")):
            self.client.post(url, {"action": action, "_selected_action": [ana.pk]})
            self.assertEqual(EmailJob.objects.filter(user=ana).order_by("-id").first().subject, subject)
        self.client.post(url, {"action": "reactivate", "_selected_action": [ana.pk]})  # ya estaba activa: sin correo
        self.assertEqual(EmailJob.objects.filter(user=ana).count(), 3)
        self.assertEqual(Notification.objects.filter(user=ana).count(), 3)


@override_settings(EMAIL_BACKEND=LOCMEM, SITE_URL=SITE)
class CreditEmailTests(TestCase):
    def setUp(self):
        self.addCleanup(translation.activate, "es")
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.admin = User.objects.create_superuser("adm@x.com", PASSWORD, name="Admin")
        self.bob = make_user("bob@example.com", "Bob Loft", language="en")

    def test_manual_credits_are_announced_in_the_account_language(self):
        self.client.force_login(self.admin)
        url = reverse("admin:accounts_user_credits", args=[self.bob.pk])
        self.client.post(url, {"operation": "add", "amount": "10", "note": "Pago por Zelle", "password": PASSWORD})
        added = job_for(self.bob, "added")
        self.assertEqual(added.subject, "10 credits added to your LoftProof account")
        self.assertIn("Your balance is now 10 credits", added.text)
        self.assertNotIn("Zelle", added.text)  # el motivo es una nota interna
        self.assertIn(f"{SITE}/en/cuenta/creditos/", added.text)
        self.client.post(url, {"operation": "remove", "amount": "4", "note": "error", "password": PASSWORD})
        removed = job_for(self.bob, "Adjustment")
        self.assertIn("removed 4 credits", removed.text)
        self.assertIn("now 6 credits", removed.text)
        self.client.post(url, {"operation": "remove", "amount": "50", "note": "error", "password": PASSWORD})
        self.assertEqual(EmailJob.objects.filter(user=self.bob).count(), 2)  # no se pudo quitar: no se avisa

    def test_card_purchase_is_confirmed_once(self):
        Purchase.objects.create(user=self.bob, credits=10, amount_cents=1000, stripe_session="cs_1")
        session = {"id": "cs_1", "payment_status": "paid", "amount_total": 1000, "currency": "usd"}
        fulfill(session)
        fulfill(session)
        paid = EmailJob.objects.get(user=self.bob)
        self.assertEqual(paid.subject, "Payment received: 10 credits in your account")
        self.assertIn("$10.00", paid.text)

    def test_inviter_gets_an_email_when_the_guest_joins(self):
        from credits.services import grant_referral

        ana = make_user("ana@example.com", "Loft Ana")
        guest = make_user("nuevo@example.com", "Palomar Nuevo", referred_by=ana)
        grant_referral(guest)
        self.assertEqual(CreditTransaction.objects.get(user=ana).amount, 3)
        invited = EmailJob.objects.get(user=ana)
        self.assertEqual(invited.subject, "Ganaste 3 créditos por invitar a Palomar Nuevo")
        self.assertNotIn("nuevo@example.com", invited.text)


@override_settings(EMAIL_BACKEND=LOCMEM, SITE_URL=SITE)
class CaseEmailTests(TestCase):
    def setUp(self):
        self.addCleanup(translation.activate, "es")
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.me = make_user("yo@x.com", "Loft Yo")
        self.vanroy = make_user("vr@x.com", "Van Roy", language="en")
        V = Pigeon.LinkStatus.VERIFIED
        gs = Pigeon.objects.create(ring="BE-18-6011245", sex="M", owner=self.vanroy, link_status=V)
        gd = Pigeon.objects.create(ring="BE-18-6011302", sex="H", owner=self.vanroy, link_status=V)
        Pigeon.objects.create(ring="BE-21-6040011", ring_raw="BELG 21 6040011", sex="M", owner=self.vanroy, sire=gs,
                              dam=gd, link_status=V)
        self.upload = PedigreeUpload.objects.create(
            user=self.me, status="verified", root={"ring": "BE-25-6100199", "sex": "M", "year": "2025"},
            nodes={"S": {"ring": "BE-21-6040011", "name": ""}, "SS": {"ring": "BE-18-6011246", "name": ""},
                   "SD": {"ring": "NL-18-2000001", "name": ""}})
        save_upload(self.upload)
        self.conflict = Dispute.objects.get(kind="disp")
        self.typo = Dispute.objects.get(kind="ring")

    def subjects(self, user):
        return list(EmailJob.objects.filter(user=user).order_by("id").values_list("subject", flat=True))

    def test_opening_a_case_names_the_ring_as_printed_and_the_parent(self):
        self.assertEqual(sorted(self.subjects(self.vanroy)), [
            "BELG 21 6040011: another loft declared a different dam",
            "BELG 21 6040011: check a doubtful ring in its pedigree"])
        opened = job_for(self.vanroy, "different dam")
        self.assertIn("NL-18-2000001 as the dam of BELG 21 6040011", opened.text)
        self.assertIn("If 90 days pass without agreement, LoftProof decides.", opened.text)
        self.assertIn(f"Open the case: {SITE}/en/caso/{self.conflict.pk}/", opened.text)
        self.assertNotIn("yo@x.com", opened.text)
        self.assertEqual(self.subjects(self.me), [])  # quien subió el pedigrí ya lo ve en pantalla

    def test_chat_messages_send_one_email_per_hour_without_the_text(self):
        EmailJob.objects.all().delete()
        for body in ("La compré en 2024.", "Tengo la factura.", "¿Me lees?"):
            cases.post_message(self.conflict, self.me, "uploader", body)
        self.assertEqual(self.subjects(self.vanroy), ["New message in the case of BELG 21 6040011"])
        self.assertNotIn("factura", EmailJob.objects.get(user=self.vanroy).text)
        self.assertEqual(Notification.objects.filter(user=self.vanroy, title__startswith="New message").count(), 3)
        cases.post_message(self.conflict, self.vanroy, "notified", "No consta esa venta.")
        self.assertEqual(self.subjects(self.me), ["Nuevo mensaje en el caso de BELG 21 6040011"])

    def test_dna_no_agreement_and_closing_reach_the_other_party(self):
        EmailJob.objects.all().delete()
        cases.do_action(self.conflict, self.vanroy, "dna")
        self.assertEqual(self.subjects(self.me), ["Pidieron una prueba de ADN en el caso de BELG 21 6040011"])
        self.assertIn("Van Roy solicitó una prueba de ADN", job_for(self.me).text)
        cases.do_action(self.conflict, self.me, "no_agreement")
        self.assertEqual(self.subjects(self.vanroy), ["No agreement in the case of BELG 21 6040011"])
        cases.do_action(self.conflict, self.vanroy, "no_agreement")
        self.assertEqual(self.subjects(self.me)[-1], "Caso de BELG 21 6040011: decide LoftProof")
        self.assertEqual(self.subjects(self.vanroy)[-1], "Case of BELG 21 6040011: LoftProof will decide")
        cases.do_action(self.typo, self.me, "withdraw")
        closed = EmailJob.objects.filter(user=self.vanroy).order_by("-id").first()
        self.assertEqual(closed.subject, "Case closed: BELG 21 6040011")
        self.assertIn("withdrew the declaration. The record stays as it was.", closed.text)

    @override_settings(PEDIGREE_CONFLICTS_BEFORE_REVIEW=3)
    def test_third_conflicting_pedigree_tells_the_account_it_is_under_review(self):
        self.me.refresh_from_db()
        self.assertEqual(self.me.strikes, 1)
        User.objects.filter(pk=self.me.pk).update(strikes=User.STRIKE_LIMIT - 1)
        again = PedigreeUpload.objects.create(
            user=User.objects.get(pk=self.me.pk), status="verified",
            root={"ring": "BE-25-6100200", "sex": "M", "year": "2025"},
            nodes={"S": {"ring": "BE-21-6040011", "name": ""}, "SD": {"ring": "NL-18-2000002", "name": ""}})
        save_upload(again)
        self.me.refresh_from_db()
        self.assertEqual(self.me.status, "review")
        review = job_for(self.me, "en revisión")
        self.assertIn(f"Subiste {User.STRIKE_LIMIT} pedigríes que no coinciden", review.text)
        self.assertIn("Tus palomas y tus datos siguen guardados", review.text)


@override_settings(EMAIL_BACKEND=LOCMEM, SITE_URL=SITE)
class LanguageMemoryTests(TestCase):
    def setUp(self):
        self.addCleanup(translation.activate, "es")
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.bob = make_user("bob@example.com", "Bob Loft", language="en")
        self.client.force_login(self.bob)

    def language(self):
        self.bob.refresh_from_db()
        return self.bob.language

    def test_only_real_pages_change_the_saved_language(self):
        for path in ("/healthz", "/robots.txt", "/api/v1/auth/me/", "/no-existe/"):
            self.client.get(path)
            self.assertEqual(self.language(), "en", path)
        self.client.get("/cuenta/")
        self.assertEqual(self.language(), "es")
        self.client.get("/en/cuenta/")
        self.assertEqual(self.language(), "en")

    def test_api_answers_and_remembers_the_language_of_the_person(self):
        response = self.client.get("/api/v1/auth/me/", HTTP_ACCEPT_LANGUAGE="es-MX,es;q=0.9")
        self.assertEqual((response.json()["language"], self.language()), ("es", "es"))
        self.client.get("/api/v1/auth/me/", HTTP_ACCEPT_LANGUAGE="de-DE,de;q=0.9")  # ni español ni inglés: inglés
        self.assertEqual(self.language(), "en")
        self.client.logout()
        for header, text in (("en-US", "Sign in to continue."), ("pt-BR", "Sign in to continue."),
                             ("es", "Inicia sesión para continuar.")):
            self.assertEqual(self.client.get("/api/v1/auth/me/", HTTP_ACCEPT_LANGUAGE=header).json()["detail"], text)
        self.client.cookies["lp_lang"] = "es"  # lo que eligió con el selector manda sobre el navegador
        self.assertEqual(self.client.get("/api/v1/auth/me/", HTTP_ACCEPT_LANGUAGE="en").json()["detail"],
                         "Inicia sesión para continuar.")

    def test_notices_and_emails_are_written_in_the_saved_language(self):
        ana = make_user("ana@example.com", "Loft Ana")
        for user in (ana, self.bob):
            notify(user, emails.account_reactivated, url="/cuenta/", email=True)
            email_user(user, emails.password_changed)
        self.assertEqual(send_pending(), (4, 0))
        by_to = {(m.to[0], m.subject) for m in mail.outbox}
        self.assertEqual(by_to, {
            ("ana@example.com", "Tu cuenta vuelve a estar activa"), ("ana@example.com", "Tu contraseña de LoftProof se cambió"),
            ("bob@example.com", "Your account is active again"), ("bob@example.com", "Your LoftProof password was changed")})
        html = next(m for m in mail.outbox if m.subject == "Your account is active again").alternatives[0][0]
        self.assertIn("max-width:600px", html)
        self.assertIn("@media (max-width:520px)", html)
        self.assertIn(f'href="{SITE}/en/cuenta/"', html)
        self.assertIn("Open in LoftProof", html)
