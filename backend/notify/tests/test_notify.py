from io import BytesIO
from types import SimpleNamespace
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation
from PIL import Image

from accounts.models import SecurityEvent, User
from legal.models import PolicyVersion
from legal.services import accept
from notify.models import Campaign, EmailJob, Notification
from notify.services import send_campaign, send_pending, unsubscribe_url
from pigeons.models import Pigeon

LOCMEM = "django.core.mail.backends.locmem.EmailBackend"


def make_user(email, name, **extra):
    user = User.objects.create_user(email, "paloma-mensajera-77", name=name, loft_name=name, email_verified=True, **extra)
    for kind in PolicyVersion.Kind.values:
        accept(user, PolicyVersion.current(kind))
    return user


@override_settings(EMAIL_BACKEND=LOCMEM, SITE_URL="https://loftproof.cloud")
class CampaignTests(TestCase):
    def setUp(self):
        call_command("cargar_politicas", verbosity=0)
        self.ana = make_user("ana@x.com", "Loft Ana", marketing_opt_in=True)
        self.bob = make_user("bob@x.com", "Bob Loft", marketing_opt_in=True, language="en")
        self.eva = make_user("eva@x.com", "Loft Eva")                      # tiene paloma, pero no aceptó novedades
        self.sin = make_user("sin@x.com", "Sin Palomas", marketing_opt_in=True)
        for user, ring in ((self.ana, "CU-25-0001"), (self.bob, "US-25-AU-0002"), (self.eva, "ES-25-0003")):
            Pigeon.objects.create(ring=ring, owner=user)
        self.admin = User.objects.create_superuser("adm@x.com", "clave-admin-12345", name="Admin")
        self.campaign = Campaign.objects.create(
            name="Lanzamiento", subject_es="Novedades de LoftProof", body_es="Hola.\n\nYa puedes buscar palomas.",
            subject_en="LoftProof news", body_en="Hello.\n\nYou can now search pigeons.", link_url="/buscar/")

    def test_marketing_goes_only_to_opted_in_owners_in_their_language(self):
        send_campaign(self.campaign, by=self.admin)
        self.campaign.refresh_from_db()
        self.assertEqual((self.campaign.recipients, self.campaign.emails_queued), (2, 2))
        self.assertEqual(Notification.objects.get(user=self.bob).title, "LoftProof news")
        self.assertFalse(Notification.objects.filter(user__in=[self.eva, self.sin]).exists())
        self.assertEqual(send_pending(), (2, 0))
        self.assertEqual(len(mail.outbox), 2)
        message = next(m for m in mail.outbox if m.to == ["ana@x.com"])
        self.assertIn("https://loftproof.cloud/buscar/", message.body)
        self.assertIn("/avisos/baja/", message.extra_headers["List-Unsubscribe"])
        html = message.alternatives[0][0]
        self.assertIn("max-width:600px", html)
        self.assertIn("width=device-width", html)
        # No se puede enviar dos veces.
        send_campaign(self.campaign, by=self.admin)
        self.assertEqual(EmailJob.objects.count(), 2)
        self.assertEqual(send_pending(), (0, 0))

    def test_service_notice_reaches_everyone_and_unsubscribe_works(self):
        self.campaign.kind, self.campaign.audience = Campaign.Kind.SERVICE, Campaign.Audience.ALL
        self.campaign.save()
        send_campaign(self.campaign)
        self.assertEqual(Notification.objects.count(), 5)
        path = unsubscribe_url(self.ana).replace("https://loftproof.cloud", "")
        self.assertContains(self.client.get(path), "darme de baja")
        self.client.post(path)
        self.ana.refresh_from_db()
        self.assertFalse(self.ana.marketing_opt_in)
        self.assertEqual(self.client.get("/avisos/baja/falso/").status_code, 404)

    def test_admin_panel_sends_campaign(self):
        self.client.force_login(self.admin)
        url = reverse("admin:notify_campaign_changelist")
        self.assertContains(self.client.get(reverse("admin:index")), "Marketing y avisos")
        self.assertContains(self.client.get(reverse("admin:notify_campaign_change", args=[self.campaign.pk])), "2 cuentas")
        self.client.post(url, {"action": "send_test", "_selected_action": [self.campaign.pk]})
        self.assertEqual(mail.outbox[0].subject, "[PRUEBA] Novedades de LoftProof")
        self.client.post(url, {"action": "send_selected", "_selected_action": [self.campaign.pk]})
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.status, "sent")


@override_settings(EMAIL_BACKEND=LOCMEM, SITE_URL="https://loftproof.cloud", SIGNUP_OPEN=True,
                   EMAIL_VERIFICATION_REQUIRED=True)
class AccountSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)

    def signup(self):
        return self.client.post(reverse("web:signup"), {
            "name": "Ana", "loft_name": "Loft Ana", "email": "ana@example.com", "country": "CU", "role": "breeder",
            "password1": "paloma-mensajera-77", "password2": "paloma-mensajera-77", "accept": "on"})

    def link(self, message):
        import re

        return re.search(r"https://loftproof\.cloud(/\S+)", message.body).group(1)

    def test_activation_gates_uploads(self):
        self.signup()
        user = User.objects.get(email="ana@example.com")
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)
        self.assertRedirects(self.client.get(reverse("web:upload_start")), reverse("web:dashboard"))
        self.assertContains(self.client.get(reverse("web:dashboard")), "Enviar de nuevo")
        self.client.post(reverse("web:resend_activation"))
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(self.client.get("/cuenta/activar/manipulado/").status_code, 302)
        user.refresh_from_db()
        self.assertFalse(user.email_verified)
        self.client.get(self.link(mail.outbox[0]))
        user.refresh_from_db()
        self.assertTrue(user.email_verified)
        self.assertEqual(self.client.get(reverse("web:upload_start")).status_code, 200)

    def test_password_reset(self):
        user = make_user("ana@example.com", "Loft Ana")
        self.assertContains(self.client.get(reverse("web:login")), reverse("web:password_reset"))
        self.client.post(reverse("web:password_reset"), {"email": "nadie@example.com"})
        self.assertEqual(len(mail.outbox), 0)
        response = self.client.post(reverse("web:password_reset"), {"email": "ana@example.com"})
        self.assertRedirects(response, reverse("web:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        page = self.client.get(self.link(mail.outbox[0]), follow=True)
        self.assertContains(page, "Elige una contraseña nueva")
        self.client.post(page.redirect_chain[-1][0], {"new_password1": "otra-clave-larga-99", "new_password2": "otra-clave-larga-99"})
        user.refresh_from_db()
        self.assertTrue(user.check_password("otra-clave-larga-99"))
        self.assertContains(self.client.get(self.link(mail.outbox[0]), follow=True), "ya no sirve")
        for _ in range(6):
            last = self.client.post(reverse("web:password_reset"), {"email": "ana@example.com"})
        self.assertContains(last, "Demasiadas solicitudes")

    def test_three_bad_images_pause_uploads_and_repeat_offenders_go_to_review(self):
        user = make_user("ana@example.com", "Loft Ana")
        self.client.force_login(user)
        empty = lambda jpeg: ({"ring": "", "raw": "", "name": "", "sex": "", "year": ""}, {},
                              SimpleNamespace(model="claude-haiku-5-5", input_tokens=900, output_tokens=20))

        def upload():
            out = BytesIO()
            Image.new("RGB", (300, 200), "white").save(out, format="JPEG")
            return self.client.post(reverse("web:upload_start"),
                                    {"photo": SimpleUploadedFile("gato.jpg", out.getvalue(), content_type="image/jpeg")}, follow=True)

        with mock.patch("pedigrees.processing.read_image", side_effect=empty) as reader:
            self.assertContains(upload(), "no parece un pedigrí")
            upload()
            page = upload()
            self.assertContains(page, "en pausa")
            user.refresh_from_db()
            self.assertIsNotNone(user.upload_blocked_until)
            self.assertEqual(user.upload_blocks, 1)
            self.assertEqual(reader.call_count, 3)
            upload()                                    # bloqueado: ni siquiera se llama a la IA
            self.assertEqual(reader.call_count, 3)
            response = self.client.post(reverse("web:upload_start"), {"manual": "1"})
            self.assertContains(response, "en pausa")
            for _ in range(2):                          # dos bloqueos más → revisión
                User.objects.filter(pk=user.pk).update(upload_blocked_until=None)
                for _ in range(3):
                    upload()
        user.refresh_from_db()
        self.assertEqual(user.upload_blocks, 3)
        self.assertEqual(user.status, User.Status.REVIEW)
        self.assertTrue(SecurityEvent.objects.filter(user=user, kind="review").exists())
        self.assertTrue(Notification.objects.filter(user=user, title__contains="revisión").exists())


class LanguageTests(TestCase):
    def test_spanish_at_root_and_english_under_en(self):
        self.addCleanup(translation.activate, "es")
        call_command("cargar_politicas", verbosity=0)
        self.assertContains(self.client.get("/"), "¿Cómo se verifica el pedigrí de una paloma?")
        self.assertContains(self.client.get("/en/"), "Racing pigeon pedigrees and digital loft")
        self.assertContains(self.client.get("/en/ranking/"), "Ranking")

    def test_home_sends_foreign_browsers_to_english(self):
        self.addCleanup(translation.activate, "es")
        call_command("cargar_politicas", verbosity=0)
        self.assertContains(self.client.get("/", HTTP_ACCEPT_LANGUAGE="es-MX,es;q=0.9,en;q=0.8"), "¿Cómo se verifica el pedigrí de una paloma?")
        for header in ("en-US,en;q=0.9", "nl-BE,nl;q=0.9"):
            response = self.client.get("/", HTTP_ACCEPT_LANGUAGE=header)
            self.assertRedirects(response, "/en/", fetch_redirect_response=False)
        # Manda la lengua principal: un navegador en polaco va al inglés aunque acepte también español.
        self.assertRedirects(self.client.get("/", HTTP_ACCEPT_LANGUAGE="pl,es;q=0.5"), "/en/",
                             fetch_redirect_response=False)
        self.assertContains(self.client.get("/", HTTP_ACCEPT_LANGUAGE="es,en;q=0.8"), "¿Cómo se verifica el pedigrí de una paloma?")
        self.assertContains(self.client.get("/", HTTP_ACCEPT_LANGUAGE="*"), "¿Cómo se verifica el pedigrí de una paloma?")
        # Sin cabecera de idioma y los robots ven siempre el español.
        self.assertContains(self.client.get("/"), "¿Cómo se verifica el pedigrí de una paloma?")
        self.assertContains(self.client.get("/", HTTP_ACCEPT_LANGUAGE="en", HTTP_USER_AGENT="Googlebot/2.1"),
                            "¿Cómo se verifica el pedigrí de una paloma?")
        # Quien elige español no vuelve a ser redirigido.
        self.client.post(reverse("set_language"), {"language": "es", "next": "/"})
        self.assertContains(self.client.get("/", HTTP_ACCEPT_LANGUAGE="en-US"), "¿Cómo se verifica el pedigrí de una paloma?")

    def test_every_page_follows_the_browser_language(self):
        self.addCleanup(translation.activate, "es")
        call_command("cargar_politicas", verbosity=0)
        for header in ("de-DE,de;q=0.9", "fr", "pt-BR,pt;q=0.9,en;q=0.5"):
            response = self.client.get("/ranking/?anio=2026", HTTP_ACCEPT_LANGUAGE=header)
            self.assertRedirects(response, "/en/ranking/?anio=2026", fetch_redirect_response=False)
        self.assertContains(self.client.get("/ranking/", HTTP_ACCEPT_LANGUAGE="es-AR"), "Ranking")
        # Lo que ya está en inglés, lo que no es una página y los formularios no se tocan.
        self.assertEqual(self.client.get("/en/ranking/", HTTP_ACCEPT_LANGUAGE="de").status_code, 200)
        self.assertEqual(self.client.get("/robots.txt", HTTP_ACCEPT_LANGUAGE="de").status_code, 200)
        self.assertEqual(self.client.get("/no-existe/", HTTP_ACCEPT_LANGUAGE="de").status_code, 404)
        self.assertNotEqual(self.client.post("/cuenta/entrar/", {}, HTTP_ACCEPT_LANGUAGE="de").status_code, 302)
        # Los robots ven la dirección que piden.
        self.assertEqual(self.client.get("/ranking/", HTTP_ACCEPT_LANGUAGE="de",
                                         HTTP_USER_AGENT="Mozilla/5.0 (compatible; bingbot/2.0)").status_code, 200)
        # Quien elige español con el selector se queda en español aunque su navegador esté en otro idioma.
        self.client.post(reverse("set_language"), {"language": "es", "next": "/ranking/"})
        self.assertEqual(self.client.get("/ranking/", HTTP_ACCEPT_LANGUAGE="de").status_code, 200)

    def test_language_switch_is_at_the_top_for_visitors(self):
        self.addCleanup(translation.activate, "es")
        call_command("cargar_politicas", verbosity=0)
        html = self.client.get("/").content.decode()
        header, _, footer = html.partition("</header>")
        self.assertIn('class="hlang"', header)
        self.assertIn('name="language" value="en"', header)
        self.assertNotIn('name="language"', footer.split('<footer', 1)[1])

    def test_language_switch_keeps_the_page(self):
        self.addCleanup(translation.activate, "es")
        response = self.client.post(reverse("set_language"), {"language": "en", "next": "/ranking/"})
        self.assertRedirects(response, "/en/ranking/", fetch_redirect_response=False)
        response = self.client.post(reverse("set_language"), {"language": "es", "next": "/en/ranking/"})
        self.assertRedirects(response, "/ranking/", fetch_redirect_response=False)
