"""Créditos: saldo, ver toda la información (1), pedigrí en PDF (3), panel del administrador y pagos con Stripe."""
import hashlib
import hmac
import json
import shutil
import tempfile
import time
from datetime import date, timedelta
from io import BytesIO
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import SecurityEvent, User
from credits import pedigree, services
from credits.models import CreditTransaction, PedigreeDownload, PigeonAccess, Purchase
from ledger.models import LedgerEntry
from legal.models import PolicyVersion
from legal.services import accept
from loft.models import LoftBird
from PIL import Image
from pigeons.models import Pigeon
from races.models import Race, Result

PASSWORD = "paloma-mensajera-77"
WEBHOOK_SECRET = "whsec_prueba"
STRIPE_ON = {"STRIPE_SECRET_KEY": "sk_test_x", "STRIPE_WEBHOOK_SECRET": WEBHOOK_SECRET, "STRIPE_CONFIGURED": True}


def signed(payload: dict, secret=WEBHOOK_SECRET):
    body = json.dumps(payload).encode()
    ts = int(time.time())
    sig = hmac.new(secret.encode(), f"{ts}.{body.decode()}".encode(), hashlib.sha256).hexdigest()
    return body, f"t={ts},v1={sig}"


@override_settings(EMAIL_VERIFICATION_REQUIRED=False)
class CreditsBase(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.ana = User.objects.create_user("ana@example.com", PASSWORD, name="Ana", loft_name="Loft Ana")
        self.bob = User.objects.create_user("bob@example.com", PASSWORD, name="Bob", loft_name="Loft Bob")
        for user in (self.ana, self.bob):
            for kind in PolicyVersion.Kind.values:
                accept(user, PolicyVersion.current(kind))
        # Familia de Ana: padres, abuelo, la paloma y una hermana con resultados.
        self.gsire = Pigeon.objects.create(ring="BE-18-1000001", sex="M", owner=self.ana)
        self.sire = Pigeon.objects.create(ring="BE-20-1000002", sex="M", owner=self.ana, sire=self.gsire)
        self.dam = Pigeon.objects.create(ring="BE-20-1000003", sex="H", owner=self.ana)
        self.bird = Pigeon.objects.create(ring="BE-23-1000004", name="Rayo", sex="M", owner=self.ana,
                                          sire=self.sire, dam=self.dam)
        self.sister = Pigeon.objects.create(ring="BE-23-1000005", name="Luna", sex="H", owner=self.ana,
                                            sire=self.sire, dam=self.dam)
        race = Race.objects.create(name="Derby Secreto del Sol", date=date(2025, 9, 1), country="ZA",
                                   tier=Race.Tier.FINAL, field_size=900)
        race2 = Race.objects.create(name="Carrera Hermana Ñandú", date=date(2025, 10, 1), country="US",
                                    tier=Race.Tier.NATIONAL, field_size=300)
        Result.objects.create(race=race, pigeon=self.bird, rank=3)
        Result.objects.create(race=race2, pigeon=self.sister, rank=12)
        Result.objects.create(race=race, pigeon=self.gsire, rank=None)

    def give(self, user, n):
        services.add(user, n, CreditTransaction.Kind.ADMIN, note="prueba")
        user.refresh_from_db()


class BalanceTests(CreditsBase):
    def test_add_and_spend_keep_a_movement_per_change(self):
        self.give(self.bob, 5)
        services.spend(self.bob, 2, CreditTransaction.Kind.LOOKUP)
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 3)
        self.assertEqual(list(CreditTransaction.objects.filter(user=self.bob).values_list("amount", flat=True)), [-2, 5])
        self.assertEqual(CreditTransaction.objects.filter(user=self.bob).first().balance_after, 3)

    def test_never_goes_negative(self):
        self.give(self.bob, 1)
        with self.assertRaises(services.NotEnoughCredits):
            services.spend(self.bob, 3, CreditTransaction.Kind.PEDIGREE)
        with self.assertRaises(services.NotEnoughCredits):
            services.remove(self.bob, 2, note="x", by=None)
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 1)

    def test_same_reference_adds_only_once(self):
        services.add(self.bob, 10, CreditTransaction.Kind.PURCHASE, reference="cs_123")
        services.add(self.bob, 10, CreditTransaction.Kind.PURCHASE, reference="cs_123")
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 10)

    def test_zero_or_negative_amounts_are_rejected(self):
        for amount in (0, -5):
            with self.assertRaises(services.CreditError):
                services.add(self.bob, amount, CreditTransaction.Kind.ADMIN)


class UnlockTests(CreditsBase):
    def test_anonymous_sees_only_the_basics(self):
        response = self.client.get(reverse("web:pigeon", args=[self.bird.ring]))
        self.assertContains(response, self.bird.ring)
        self.assertNotContains(response, "Derby Secreto del Sol")
        self.assertNotContains(response, self.sister.ring)
        self.assertContains(response, reverse("web:signup"))

    def test_owner_sees_everything_for_free(self):
        self.client.force_login(self.ana)
        response = self.client.get(reverse("web:pigeon", args=[self.bird.ring]))
        self.assertContains(response, "Derby Secreto del Sol")
        self.assertContains(response, self.sister.ring)
        self.assertNotContains(response, reverse("web:pigeon_unlock", args=[self.bird.ring]))

    def test_unlock_charges_one_credit_once(self):
        self.give(self.bob, 2)
        self.client.force_login(self.bob)
        page = reverse("web:pigeon", args=[self.bird.ring])
        self.assertNotContains(self.client.get(page), "Derby Secreto del Sol")
        url = reverse("web:pigeon_unlock", args=[self.bird.ring])
        self.client.post(url, {"next": page})
        self.client.post(url, {"next": page})  # doble clic: no cobra otra vez
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 1)
        self.assertEqual(PigeonAccess.objects.filter(user=self.bob, pigeon=self.bird).count(), 1)
        response = self.client.get(page)
        self.assertContains(response, "Derby Secreto del Sol")
        self.assertContains(response, self.sister.ring)

    def test_unlock_without_credits_sends_to_buy_page_and_charges_nothing(self):
        self.client.force_login(self.bob)
        response = self.client.post(reverse("web:pigeon_unlock", args=[self.bird.ring]))
        self.assertRedirects(response, reverse("web:credits") + "?next=" + reverse("web:pigeon", args=[self.bird.ring]),
                             fetch_redirect_response=False)
        self.assertFalse(PigeonAccess.objects.exists())

    def test_access_expires(self):
        self.give(self.bob, 1)
        services.unlock(self.bob, self.bird)
        PigeonAccess.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertFalse(services.can_see_full(self.bob, self.bird))

    def test_pigeons_in_my_loft_and_admin_are_free(self):
        LoftBird.objects.create(user=self.bob, pigeon=self.sister)
        self.assertTrue(services.is_free_for(self.bob, self.sister))
        admin = User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        self.assertTrue(services.is_free_for(admin, self.bird))
        self.assertIsNone(services.unlock(admin, self.bird))

    def test_unlock_is_post_only_and_needs_login(self):
        url = reverse("web:pigeon_unlock", args=[self.bird.ring])
        self.assertEqual(self.client.post(url).status_code, 302)  # al login
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_search_panel_is_gated_too(self):
        self.client.force_login(self.bob)
        response = self.client.get(reverse("web:search"), {"q": self.bird.ring, "sel": self.bird.ring})
        self.assertContains(response, reverse("web:pigeon_unlock", args=[self.bird.ring]))
        self.assertNotContains(response, "Derby Secreto del Sol")


class PedigreeTests(CreditsBase):
    def download(self, user):
        self.client.force_login(user)
        return self.client.post(reverse("web:pedigree_pdf", args=[self.bird.ring]))

    def test_snapshot_has_tree_and_family_results(self):
        data = pedigree.snapshot(self.bird)
        self.assertEqual(data["tree"][0]["ring"], self.bird.ring)
        self.assertEqual(data["tree"][1]["ring"], self.sire.ring)
        self.assertEqual(data["tree"][3]["ring"], self.gsire.ring)  # abuelo paterno
        self.assertEqual(data["tree"][3]["best"][0]["rank"], None)
        self.assertEqual(data["results"][0]["race"], "Derby Secreto del Sol")
        rings = [r["ring"] for r in data["relatives"]]
        self.assertIn(self.sister.ring, rings)
        self.assertEqual(len(data["tree"]), 15)

    def test_download_costs_three_credits_and_is_a_pdf(self):
        self.give(self.bob, 5)
        response = self.download(self.bob)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 2)
        record = PedigreeDownload.objects.get(user=self.bob)
        self.assertEqual(record.charged, 3)
        self.assertIn(record.code, response["Content-Disposition"])
        self.assertEqual(record.fingerprint, pedigree.fingerprint(record.snapshot))

    def test_second_download_within_the_period_is_free_and_does_not_chain(self):
        self.give(self.bob, 3)
        self.download(self.bob)
        self.assertEqual(self.download(self.bob).status_code, 200)
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 0)
        self.assertEqual(list(PedigreeDownload.objects.values_list("charged", flat=True)), [0, 3])
        PedigreeDownload.objects.filter(charged=3).update(created_at=timezone.now() - timedelta(days=8))
        self.assertEqual(services.pedigree_price(self.bob, self.bird), 3)  # la descarga gratis no alarga el plazo

    def test_without_credits_nothing_is_charged_or_saved(self):
        self.give(self.bob, 2)
        response = self.download(self.bob)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("web:credits"), response["Location"])
        self.assertFalse(PedigreeDownload.objects.exists())
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 2)

    def test_owner_pays_too_but_admin_does_not(self):
        self.assertEqual(services.pedigree_price(self.ana, self.bird), 3)
        admin = User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        for kind in PolicyVersion.Kind.values:
            accept(admin, PolicyVersion.current(kind))
        self.assertEqual(self.download(admin).status_code, 200)
        self.assertEqual(PedigreeDownload.objects.get(user=admin).charged, 0)

    def test_pdf_renders_in_english(self):
        data = pedigree.snapshot(self.bird)
        pdf = pedigree.render(data, "ABCDEF123456", "https://loftproof.cloud/verificar/ABCDEF123456/", "en")
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_verification_page(self):
        self.give(self.bob, 3)
        self.download(self.bob)
        record = PedigreeDownload.objects.get()
        self.client.logout()
        response = self.client.get(reverse("web:verify_pedigree", args=[record.code.lower()]))
        self.assertContains(response, self.bird.ring)
        self.assertContains(response, self.sire.ring)
        self.assertNotContains(response, "bob@example.com")  # no dice quién lo descargó
        self.assertContains(response, record.fingerprint)
        # Si alguien altera el registro, deja de coincidir.
        record.snapshot["tree"][1]["ring"] = "BE-20-9999999"
        record.save(update_fields=["snapshot"])
        response = self.client.get(reverse("web:verify_pedigree", args=[record.code]))
        self.assertContains(response, "No coincide")
        self.assertEqual(self.client.get(reverse("web:verify_pedigree", args=["NOEXISTE1234"])).status_code, 404)

    def test_verify_form_redirects_to_code(self):
        response = self.client.get(reverse("web:verify_form"), {"codigo": " ab-cd12 "})
        self.assertRedirects(response, reverse("web:verify_pedigree", args=["ABCD12"]), fetch_redirect_response=False)

    def test_others_cannot_see_my_credits_page_data(self):
        self.give(self.bob, 3)
        self.download(self.bob)
        code = PedigreeDownload.objects.get().code
        self.client.force_login(self.ana)
        response = self.client.get(reverse("web:credits"))
        self.assertNotContains(response, code)
        self.assertContains(response, "0<small>")


class AdminCreditsTests(CreditsBase):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        self.url = reverse("admin:accounts_user_credits", args=[self.bob.pk])

    def adjust(self, operation="add", amount="10", note="Pago por Zelle", password=PASSWORD):
        return self.client.post(self.url, {"operation": operation, "amount": amount, "note": note,
                                           "password": password}, follow=True)

    def balance(self):
        self.bob.refresh_from_db()
        return self.bob.credits

    def test_admin_adds_and_removes_credits_with_a_reason(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.url), "Saldo actual")
        self.adjust()
        self.assertEqual(self.balance(), 10)
        tx = CreditTransaction.objects.get(user=self.bob)
        self.assertEqual((tx.kind, tx.created_by, tx.note), ("admin", self.admin, "Pago por Zelle"))
        self.assertTrue(LedgerEntry.objects.filter(action="credits.add").exists())
        self.adjust("remove", "50", "error")
        self.assertEqual(self.balance(), 10)  # no deja quitar más de lo que hay
        self.adjust("remove", "4", "error al sumar")
        self.assertEqual(self.balance(), 6)

    def test_reason_is_required(self):
        self.client.force_login(self.admin)
        self.adjust(note="")
        self.assertEqual(self.balance(), 0)

    def test_users_cannot_reach_the_credits_screen(self):
        self.assertEqual(self.adjust().redirect_chain[0][0].split("?")[0], reverse("admin:login"))  # sin sesión
        for user in (self.bob, User.objects.create_user("mod@example.com", PASSWORD, name="Mod", is_staff=True)):
            self.client.force_login(user)
            self.adjust(amount="100", note="yo mismo")
        self.assertEqual(self.balance(), 0)

    @override_settings(ADMIN_SUPERUSER_ONLY=False)
    def test_staff_with_every_permission_but_not_superuser_cannot_adjust(self):
        from django.contrib.auth.models import Permission

        mod = User.objects.create_user("mod@example.com", PASSWORD, name="Mod", is_staff=True)
        mod.user_permissions.set(Permission.objects.all())
        self.client.force_login(mod)
        self.assertEqual(self.client.get(reverse("admin:accounts_user_changelist")).status_code, 200)  # entra al panel
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.adjust(amount="100").status_code, 403)
        self.assertEqual(self.balance(), 0)

    def test_password_is_asked_on_every_adjustment(self):
        self.client.force_login(self.admin)
        self.adjust(password="")
        self.assertContains(self.adjust(password="no-es-esta-clave"), "La contraseña no es correcta")
        self.assertEqual(self.balance(), 0)
        self.assertFalse(CreditTransaction.objects.filter(user=self.bob).exists())
        event = SecurityEvent.objects.get(kind=SecurityEvent.Kind.ADMIN_PASSWORD)
        self.assertEqual(event.user, self.admin)
        self.assertIn("bob@example.com", event.detail)

    @override_settings(LOGIN_ATTEMPTS_LIMIT=3)
    def test_wrong_passwords_block_adjustments_for_a_while(self):
        self.client.force_login(self.admin)
        for _attempt in range(3):
            self.adjust(password="no-es-esta-clave")
        self.assertContains(self.adjust(), "Demasiadas contraseñas incorrectas")  # ni con la buena
        self.assertEqual(self.balance(), 0)

    @override_settings(ADMIN_CREDIT_ADJUSTS_PER_HOUR=2)
    def test_adjustments_per_hour_are_limited(self):
        self.client.force_login(self.admin)
        for _time in range(2):
            self.adjust(amount="1")
        self.assertContains(self.adjust(amount="1"), "ajustes en la última hora")
        self.assertEqual(self.balance(), 2)

    def test_get_never_changes_the_balance_and_post_needs_csrf(self):
        self.client.force_login(self.admin)
        self.client.get(self.url, {"operation": "add", "amount": "10", "note": "x", "password": PASSWORD})
        self.assertEqual(self.balance(), 0)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.admin)
        response = strict.post(self.url, {"operation": "add", "amount": "10", "note": "x", "password": PASSWORD})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.balance(), 0)

    def test_the_website_and_the_api_have_no_way_to_add_credits(self):
        """Un criador no puede subirse el saldo: ni con campos de más en sus formularios ni por la API."""
        self.client.force_login(self.bob)
        self.client.post(reverse("web:credits"), {"credits": "500", "amount": "500"})
        self.client.post("/api/v1/auth/me/", {"credits": 500}, content_type="application/json")
        self.client.patch("/api/v1/auth/me/", {"credits": 500}, content_type="application/json")
        self.assertEqual(self.balance(), 0)

    def test_admin_can_search_users_and_see_balance(self):
        self.give(self.bob, 7)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin:accounts_user_changelist"), {"q": "bob@"})
        self.assertContains(response, "bob@example.com")
        response = self.client.get(reverse("admin:accounts_user_change", args=[self.bob.pk]))
        self.assertContains(response, "7 créditos")
        for name in ("credittransaction", "manualadjustment", "purchase", "pigeonaccess", "pedigreedownload"):
            self.assertEqual(self.client.get(reverse(f"admin:credits_{name}_changelist")).status_code, 200, name)

    def test_search_by_phone_loft_name_and_email(self):
        self.bob.phone = "+1 (305) 555-0100"
        self.bob.save()
        self.assertEqual(self.bob.phone, "+13055550100")
        self.give(self.bob, 7)
        self.client.force_login(self.admin)
        url = reverse("admin:accounts_user_changelist")
        for term in ("305-555-0100", "(305) 555 0100", "+13055550100", "5550100", "Loft Bob", "bob@example.com"):
            response = self.client.get(url, {"q": term})
            self.assertContains(response, "bob@example.com", msg_prefix=term)
            self.assertNotContains(response, "ana@example.com", msg_prefix=term)
            self.assertContains(response, reverse("admin:accounts_user_credits", args=[self.bob.pk]))  # botón Créditos
        self.assertNotContains(self.client.get(url, {"q": "999-000-1111"}), "bob@example.com")

    def test_manual_credits_log_shows_only_admin_adjustments(self):
        services.add(self.ana, 5, CreditTransaction.Kind.BONUS, note="Bienvenida de Ana")
        self.client.force_login(self.admin)
        self.adjust(amount="12", note="Pago por Zelle del día 12")
        url = reverse("admin:credits_manualadjustment_changelist")
        response = self.client.get(url)
        self.assertContains(response, "Pago por Zelle del día 12")
        self.assertContains(response, "bob@example.com")
        self.assertNotContains(response, "Bienvenida de Ana")
        self.assertContains(self.client.get(url, {"op": "add"}), "Pago por Zelle del día 12")
        self.assertNotContains(self.client.get(url, {"op": "remove"}), "Pago por Zelle del día 12")
        tx = CreditTransaction.objects.get(user=self.bob)
        self.assertEqual(self.client.get(reverse("admin:credits_manualadjustment_add")).status_code, 403)
        self.client.post(reverse("admin:credits_manualadjustment_delete", args=[tx.pk]), {"post": "yes"})
        self.assertTrue(CreditTransaction.objects.filter(pk=tx.pk).exists())  # el registro no se borra

    def test_balance_cannot_be_edited_directly(self):
        self.client.force_login(self.admin)
        form = self.client.get(reverse("admin:accounts_user_change", args=[self.bob.pk])).content.decode()
        self.assertNotIn('name="credits"', form)


class StripeTests(CreditsBase):
    def session(self, sid="cs_test_1", amount=1000, status="paid", currency="usd"):
        return {"id": sid, "object": "checkout.session", "payment_status": status, "amount_total": amount,
                "currency": currency}

    def event(self, session, kind="checkout.session.completed"):
        return {"id": "evt_1", "object": "event", "type": kind, "data": {"object": session}}

    def post_webhook(self, payload, secret=WEBHOOK_SECRET):
        body, sig = signed(payload, secret)
        return self.client.post(reverse("stripe_webhook"), body, content_type="application/json",
                                HTTP_STRIPE_SIGNATURE=sig)

    def test_buy_without_stripe_explains_how_to_get_credits(self):
        self.client.force_login(self.bob)
        response = self.client.post(reverse("web:credits_buy"), {"credits": "10"}, follow=True)
        self.assertContains(response, "contact@")
        self.assertFalse(Purchase.objects.exists())
        self.assertEqual(self.client.post(reverse("stripe_webhook"), b"{}", content_type="application/json")
                         .status_code, 404)

    @override_settings(**STRIPE_ON)
    def test_checkout_creates_pending_purchase(self):
        self.client.force_login(self.bob)
        fake = {"id": "cs_test_1", "url": "https://checkout.stripe.com/c/pay/cs_test_1"}
        with mock.patch("stripe.checkout.Session.create", return_value=fake) as create:
            response = self.client.post(reverse("web:credits_buy"), {"credits": "10"})
        self.assertEqual(response["Location"], fake["url"])
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["line_items"][0]["price_data"]["unit_amount"], 1000)
        purchase = Purchase.objects.get()
        self.assertEqual((purchase.credits, purchase.amount_cents, purchase.status), (10, 1000, "pending"))
        self.assertEqual(self.client.post(reverse("web:credits_buy"), {"credits": "7"}).status_code, 400)
        self.assertNotIn("{CHECKOUT_SESSION_ID}", kwargs["cancel_url"])  # Stripe solo lo rellena en success_url
        response = self.client.get(reverse("web:credits"), {"pago": "cancelado"}, follow=True)
        self.assertContains(response, "No se cobró nada")

    @override_settings(**STRIPE_ON)
    def test_webhook_adds_credits_once(self):
        Purchase.objects.create(user=self.bob, credits=10, amount_cents=1000, stripe_session="cs_test_1")
        for _ in range(2):  # Stripe puede avisar dos veces
            self.assertEqual(self.post_webhook(self.event(self.session())).status_code, 200)
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 10)
        self.assertEqual(Purchase.objects.get().status, "paid")

    @override_settings(**STRIPE_ON)
    def test_webhook_rejects_bad_signature_and_wrong_amount(self):
        Purchase.objects.create(user=self.bob, credits=10, amount_cents=1000, stripe_session="cs_test_1")
        self.assertEqual(self.post_webhook(self.event(self.session()), secret="whsec_falso").status_code, 400)
        self.assertEqual(self.client.post(reverse("stripe_webhook"), b"{}", content_type="application/json")
                         .status_code, 400)
        self.post_webhook(self.event(self.session(amount=100)))
        self.post_webhook(self.event(self.session(status="unpaid")))
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 0)

    @override_settings(**STRIPE_ON)
    def test_expired_session_marks_purchase(self):
        Purchase.objects.create(user=self.bob, credits=5, amount_cents=500, stripe_session="cs_test_2")
        self.post_webhook(self.event(self.session("cs_test_2", status="unpaid"), "checkout.session.expired"))
        self.assertEqual(Purchase.objects.get().status, "expired")

    @override_settings(**STRIPE_ON)
    def test_return_page_checks_payment_and_belongs_to_buyer(self):
        Purchase.objects.create(user=self.bob, credits=10, amount_cents=1000, stripe_session="cs_test_1")
        self.client.force_login(self.ana)
        url = reverse("web:credits_return") + "?session_id=cs_test_1"
        self.assertEqual(self.client.get(url).status_code, 404)  # no es su compra
        self.client.force_login(self.bob)
        with mock.patch("stripe.checkout.Session.retrieve", return_value=self.session()):
            self.client.get(url)
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 10)


SIGNUP = {"name": "Nuevo", "loft_name": "Loft Nuevo", "email": "nuevo@example.com", "country": "CU",
          "role": "breeder", "password1": PASSWORD, "password2": PASSWORD, "accept": "on"}


@override_settings(SIGNUP_OPEN=True, SIGNUP_INVITE_CODE="")
class WelcomeCreditsTests(CreditsBase):
    def test_new_account_gets_five_credits_once(self):
        response = self.client.post(reverse("web:signup"), SIGNUP, follow=True)
        self.assertContains(response, "Te regalamos 5 créditos")
        user = User.objects.get(email="nuevo@example.com")
        self.assertEqual(user.credits, 5)
        services.grant_welcome(user)  # repetido: no suma otra vez
        user.refresh_from_db()
        self.assertEqual(user.credits, 5)
        self.assertEqual(CreditTransaction.objects.get(user=user).kind, "bonus")

    @override_settings(EMAIL_VERIFICATION_REQUIRED=True)
    def test_with_email_verification_they_arrive_on_activation(self):
        from django.core import signing

        from web.views import ACTIVATE_SALT

        self.client.post(reverse("web:signup"), SIGNUP)
        user = User.objects.get(email="nuevo@example.com")
        self.assertEqual(user.credits, 0)
        token = signing.dumps({"u": user.pk, "e": user.email}, salt=ACTIVATE_SALT)
        self.client.get(reverse("web:activate", args=[token]))
        self.client.get(reverse("web:activate", args=[token]))  # el enlace dos veces: un solo regalo
        user.refresh_from_db()
        self.assertEqual(user.credits, 5)

    @override_settings(CREDITS_WELCOME=0)
    def test_can_be_turned_off(self):
        self.client.post(reverse("web:signup"), SIGNUP)
        self.assertEqual(User.objects.get(email="nuevo@example.com").credits, 0)


@override_settings(SIGNUP_OPEN=True, SIGNUP_INVITE_CODE="lp-general")
class ReferralTests(CreditsBase):
    def signup(self, code="", **extra):
        data = {**SIGNUP, "invite_code": code, **extra}
        return self.client.post(reverse("web:signup"), data, follow=True)

    def test_every_account_has_its_own_code(self):
        self.assertRegex(self.ana.referral_code, r"^[A-HJ-NP-Z2-9]{8}$")
        self.assertNotEqual(self.ana.referral_code, self.bob.referral_code)

    def test_code_is_optional(self):
        response = self.signup()
        self.assertContains(response, "Te regalamos 5 créditos")
        self.assertIsNone(User.objects.get(email="nuevo@example.com").referred_by)

    def test_inviter_gets_three_credits_and_a_notice(self):
        from notify.models import Notification

        before = self.ana.credits
        self.signup(self.ana.referral_code.lower())  # en minúsculas también vale
        new = User.objects.get(email="nuevo@example.com")
        self.assertEqual(new.referred_by, self.ana)
        self.assertEqual(new.credits, 5)  # el invitado recibe solo los de bienvenida
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.credits, before + 3)
        tx = CreditTransaction.objects.get(user=self.ana, kind="referral")
        self.assertEqual((tx.amount, tx.note), (3, "Invitaste a Loft Nuevo"))
        self.assertTrue(Notification.objects.filter(user=self.ana, title__contains="3 créditos").exists())
        self.assertTrue(LedgerEntry.objects.filter(action="credits.referral").exists())
        services.grant_referral(new)  # repetido: no suma otra vez
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.credits, before + 3)

    def test_link_fills_in_the_code(self):
        response = self.client.get(reverse("web:signup") + f"?ref={self.ana.referral_code}")
        self.assertContains(response, f'value="{self.ana.referral_code}"')

    def test_wrong_code_is_explained_and_general_code_gives_nothing(self):
        self.assertContains(self.signup("NOEXISTE"), "No existe ese código de invitación")
        self.assertFalse(User.objects.filter(email="nuevo@example.com").exists())
        self.signup("lp-general")
        self.assertIsNone(User.objects.get(email="nuevo@example.com").referred_by)
        self.assertFalse(CreditTransaction.objects.filter(kind="referral").exists())

    def test_suspended_inviter_code_does_not_work(self):
        User.objects.filter(pk=self.ana.pk).update(status=User.Status.SUSPENDED)
        self.assertContains(self.signup(self.ana.referral_code), "No existe ese código de invitación")

    @override_settings(EMAIL_VERIFICATION_REQUIRED=True)
    def test_with_email_verification_credits_arrive_on_activation(self):
        from django.core import signing

        from web.views import ACTIVATE_SALT

        before = self.ana.credits
        self.signup(self.ana.referral_code)
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.credits, before)  # todavía no: falta activar
        new = User.objects.get(email="nuevo@example.com")
        token = signing.dumps({"u": new.pk, "e": new.email}, salt=ACTIVATE_SALT)
        self.client.get(reverse("web:activate", args=[token]))
        self.client.get(reverse("web:activate", args=[token]))
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.credits, before + 3)

    @override_settings(REFERRALS_PER_MONTH=2)
    def test_monthly_limit(self):
        for n in range(3):
            invited = User.objects.create_user(f"inv{n}@example.com", PASSWORD, name=f"Inv {n}", referred_by=self.ana)
            services.grant_referral(invited)
        self.assertEqual(CreditTransaction.objects.filter(user=self.ana, kind="referral").count(), 2)

    @override_settings(SIGNUP_OPEN=False)
    def test_closed_signup_accepts_a_fancier_code(self):
        self.assertContains(self.signup(""), "El código de invitación no es válido")
        self.signup(self.bob.referral_code)
        self.assertEqual(User.objects.get(email="nuevo@example.com").referred_by, self.bob)

    def test_credits_page_shows_code_and_link(self):
        self.client.force_login(self.ana)
        response = self.client.get(reverse("web:credits"))
        self.assertContains(response, self.ana.referral_code)
        self.assertContains(response, f"/cuenta/registro/?ref={self.ana.referral_code}")


class NoInfoAndPedigreePageTests(CreditsBase):
    def setUp(self):
        super().setUp()
        self.lonely = Pigeon.objects.create(ring="CU-24-5550001", owner=self.ana)  # sin padres, hijos ni resultados

    def test_nothing_more_to_show_is_never_charged(self):
        self.give(self.bob, 5)
        self.client.force_login(self.bob)
        page = reverse("web:pigeon", args=[self.lonely.ring])
        response = self.client.get(page)
        self.assertContains(response, "No tenemos más información de esta paloma")
        self.assertNotContains(response, reverse("web:pigeon_unlock", args=[self.lonely.ring]))
        self.assertNotContains(response, reverse("web:pedigree_pdf", args=[self.lonely.ring]))
        response = self.client.post(reverse("web:pigeon_unlock", args=[self.lonely.ring]), {"next": page}, follow=True)
        self.assertContains(response, "no tenemos más información")
        self.client.post(reverse("web:pedigree_pdf", args=[self.lonely.ring]))
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.credits, 5)
        self.assertFalse(PigeonAccess.objects.exists())
        self.assertFalse(PedigreeDownload.objects.exists())

    def test_a_pigeon_with_only_children_has_information(self):
        Pigeon.objects.create(ring="CU-25-5550002", owner=self.ana, sire=self.lonely)
        self.assertTrue(services.has_more_info(self.lonely))

    def test_owner_sees_the_four_generation_pedigree_for_free(self):
        self.client.force_login(self.ana)
        response = self.client.get(reverse("web:pedigree", args=[self.bird.ring]))
        self.assertEqual(response.status_code, 200)
        for ring in (self.sire.ring, self.dam.ring, self.gsire.ring):
            self.assertContains(response, ring)
        self.assertContains(response, "Qué significa el estado de cada paloma")
        self.assertContains(response, "Sin prueba todavía")

    def test_others_need_to_unlock_it_first(self):
        url = reverse("web:pedigree", args=[self.bird.ring])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.give(self.bob, 1)
        self.client.force_login(self.bob)
        self.assertRedirects(self.client.get(url), reverse("web:pigeon", args=[self.bird.ring]) + "#desbloquear",
                             fetch_redirect_response=False)
        services.unlock(self.bob, self.bird)
        self.assertContains(self.client.get(url), self.gsire.ring)

    def test_pdf_explains_unverified_links(self):
        from reportlab import rl_config

        data = pedigree.snapshot(self.bird)
        self.assertEqual(data["tree"][1]["link_status"], "pending")
        old = rl_config.pageCompression
        rl_config.pageCompression = 0  # texto legible dentro del PDF
        try:
            pdf = pedigree.render(data, "ABCDEF123456", "https://loftproof.cloud/verificar/ABCDEF123456/")
        finally:
            rl_config.pageCompression = old
        self.assertIn(b"Sin prueba todav", pdf)
        self.assertIn(b"Lo declar", pdf)  # «Lo declaró quien subió el pedigrí, pero aún no hay prueba…»


def make_photo(size=(1600, 1200), color=(40, 120, 200), fmt="JPEG", exif_gps=False):
    """Una foto de prueba en memoria. Con exif_gps lleva una ubicación GPS, que debe desaparecer al guardarla."""
    img = Image.new("RGB", size, color)
    out = BytesIO()
    kwargs = {}
    if exif_gps and fmt == "JPEG":
        exif = Image.Exif()
        exif[0x8825] = {1: "N", 2: (25.0, 46.0, 0.0), 3: "W", 4: (80.0, 11.0, 0.0)}  # GPSInfo
        kwargs["exif"] = exif
    img.save(out, format=fmt, **kwargs)
    return out.getvalue()


class PedigreePhotoTests(CreditsBase):
    """Foto opcional de la paloma en el pedigrí: solo si está en el palomar de quien descarga."""

    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        self.settings_override = override_settings(MEDIA_ROOT=self.media)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.give(self.bob, 20)
        self.url = reverse("web:pedigree_pdf", args=[self.bird.ring])

    def upload(self, raw, name="paloma.jpg", ctype="image/jpeg", **extra):
        return self.client.post(self.url, {"photo": SimpleUploadedFile(name, raw, content_type=ctype), **extra})

    def in_loft(self, user):
        return LoftBird.objects.create(user=user, pigeon=self.bird)

    def test_pdf_with_photo_is_bigger_and_snapshot_keeps_only_its_fingerprint(self):
        pdf_plain = pedigree.render(pedigree.snapshot(self.bird), "ABCDEF123456", "https://x.test/v/", "es")
        photo = make_photo(color=(200, 30, 30))
        data = pedigree.snapshot(self.bird, photo)
        self.assertEqual(len(data["photo_sha256"]), 64)
        self.assertNotIn("photo_sha256", pedigree.snapshot(self.bird))  # sin foto, el registro queda como antes
        pdf_photo = pedigree.render(data, "ABCDEF123456", "https://x.test/v/", "es", photo)
        self.assertTrue(pdf_photo.startswith(b"%PDF"))
        self.assertGreater(len(pdf_photo), len(pdf_plain))

    def test_corrupt_photo_does_not_break_the_pdf(self):
        pdf = pedigree.render(pedigree.snapshot(self.bird), "ABCDEF123456", "https://x.test/v/", "es", b"no soy una foto")
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_owner_of_the_loft_bird_can_attach_a_photo_and_it_is_saved_without_gps_and_small(self):
        record = self.in_loft(self.bob)
        self.client.force_login(self.bob)
        response = self.upload(make_photo(size=(3000, 2000), exif_gps=True))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        record.refresh_from_db()
        self.assertTrue(record.photo)
        with record.photo.open("rb") as handle:
            saved = Image.open(BytesIO(handle.read()))
        self.assertLessEqual(max(saved.size), 900)
        self.assertFalse(saved.getexif())  # sin metadatos: ni GPS ni modelo del teléfono
        self.assertIn("photo_sha256", PedigreeDownload.objects.get().snapshot)

    def test_without_the_bird_in_the_loft_the_photo_is_ignored_and_nothing_is_stored(self):
        self.client.force_login(self.bob)
        response = self.upload(make_photo())
        self.assertEqual(response.status_code, 200)  # el PDF sale igual, sin foto
        self.assertNotIn("photo_sha256", PedigreeDownload.objects.get().snapshot)
        self.assertFalse(LoftBird.objects.exists())

    def test_invalid_file_is_rejected_before_charging(self):
        self.in_loft(self.bob)
        self.client.force_login(self.bob)
        before = services.balance(self.bob)
        response = self.upload(b"%PDF-1.4 esto no es una foto", name="x.jpg")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(services.balance(self.bob), before)
        self.assertFalse(PedigreeDownload.objects.exists())
        self.assertFalse(LoftBird.objects.get().photo)

    def test_saved_photo_is_reused_only_when_asked(self):
        record = self.in_loft(self.bob)
        self.client.force_login(self.bob)
        self.upload(make_photo())
        record.refresh_from_db()
        first = record.photo.name
        self.client.post(self.url)  # sin casilla: sale sin foto
        self.client.post(self.url, {"use_saved_photo": "1"})
        shas = [d.snapshot.get("photo_sha256") for d in PedigreeDownload.objects.order_by("id")]
        self.assertIsNotNone(shas[0])
        self.assertIsNone(shas[1])
        self.assertIsNotNone(shas[2])
        record.refresh_from_db()
        self.assertEqual(record.photo.name, first)  # reutilizar no crea otro archivo

    def test_new_photo_replaces_the_old_file(self):
        record = self.in_loft(self.bob)
        self.client.force_login(self.bob)
        self.upload(make_photo(color=(10, 10, 10)))
        record.refresh_from_db()
        old = record.photo.name
        self.upload(make_photo(color=(240, 240, 240)))
        record.refresh_from_db()
        self.assertNotEqual(record.photo.name, old)
        self.assertFalse(record.photo.storage.exists(old))

    def test_saved_photo_is_private(self):
        record = self.in_loft(self.bob)
        self.client.force_login(self.bob)
        self.upload(make_photo())
        photo_url = reverse("web:pigeon_photo", args=[self.bird.ring])
        self.assertEqual(self.client.get(photo_url)["Content-Type"], "image/jpeg")
        self.client.force_login(self.ana)  # la dueña de la paloma, pero no es su foto
        self.assertEqual(self.client.get(photo_url).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(photo_url).status_code, 302)  # sin sesión, al login
        record.refresh_from_db()
        self.assertTrue(record.photo)

    def test_failed_download_does_not_save_the_photo(self):
        record = self.in_loft(self.bob)
        self.client.force_login(self.bob)
        with mock.patch("credits.pedigree.render", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.upload(make_photo())
        record.refresh_from_db()
        self.assertFalse(record.photo)

    def test_upload_field_only_shows_for_birds_in_my_loft(self):
        self.client.force_login(self.bob)
        page = reverse("web:pigeon", args=[self.bird.ring])
        self.assertNotContains(self.client.get(page), 'name="photo"')
        self.in_loft(self.bob)
        self.assertContains(self.client.get(page), 'name="photo"')
        self.assertContains(self.client.get(page), 'enctype="multipart/form-data"')
