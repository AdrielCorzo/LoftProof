"""Auditoría de accesos: al panel solo entra el administrador y nadie ve ni cambia datos de otra cuenta."""
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from legal.models import PolicyVersion
from legal.services import accept
from loft import services
from loft.models import PigeonNote, RecordUpload, SeasonBird
from pedigrees.models import Dispute, PedigreeUpload
from pigeons.models import Pigeon
from web.tests.test_loft_web import MEDIA
from web.tests.test_web import jpeg_file

PASSWORD = "paloma-mensajera-77"


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_VERIFICATION_REQUIRED=False, SIGNUP_OPEN=True)
class AccessTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.ana = User.objects.create_user("ana@example.com", PASSWORD, name="Ana", loft_name="Loft Ana")
        self.eve = User.objects.create_user("eve@example.com", PASSWORD, name="Eve", loft_name="Loft Eve")
        for user in (self.ana, self.eve):
            for kind in PolicyVersion.Kind.values:
                accept(user, PolicyVersion.current(kind))
        # Datos de Ana.
        self.season = services.season_for(self.ana, 2025)
        self.pair, _ = services.add_pair(self.season, 1, "BE-21-6040011", "BE-21-6040055")
        self.entry, _ = services.add_youngster(self.pair, "BE-25-6100101")
        self.young = self.entry.pigeon
        services.add_note(self.ana, self.young, "sold", "Vendida a Pedro por 500")
        self.record = RecordUpload(user=self.ana, season=self.season, data={"pairs": [], "birds": [{"ring": "CU-24-1"}]})
        self.record.photo.save("r.jpg", ContentFile(jpeg_file().read()), save=True)
        self.pedigree = PedigreeUpload(user=self.ana, root={"ring": "BE-25-6100101"})
        self.pedigree.photo.save("p.jpg", ContentFile(jpeg_file().read()), save=True)
        self.dispute = Dispute.objects.create(upload=self.pedigree, pigeon=self.young, position="S",
                                              declared_ring="BE-21-0000001", kind="disp", issues=[])

    # ------------------------------------------------------------ panel de administración
    def test_breeders_never_reach_the_admin_panel(self):
        self.client.force_login(self.ana)
        for name in ("admin:index", "admin:pigeons_pigeon_changelist", "admin:accounts_user_changelist",
                     "admin:loft_pigeonnote_changelist", "admin:pigeons_scoringconfig_changelist"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn("login", response["Location"])

    def test_staff_without_superuser_is_also_kept_out(self):
        staff = User.objects.create_user("mod@example.com", PASSWORD, name="Mod", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        admin = User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)

    def test_signup_cannot_grant_admin_rights(self):
        self.client.post(reverse("web:signup"), {
            "name": "Mallory", "loft_name": "X", "email": "mal@example.com", "country": "US", "role": "admin",
            "password1": PASSWORD, "password2": PASSWORD, "accept": "on",
            "is_staff": "on", "is_superuser": "on", "status": "active", "strikes": "0"})
        user = User.objects.filter(email="mal@example.com").first()
        if user:  # «admin» no es un uso válido: el alta se rechaza o se crea sin privilegios
            self.assertFalse(user.is_staff or user.is_superuser)

    def test_admin_login_is_throttled(self):
        User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        url = reverse("admin:login")
        for _ in range(5):
            self.client.post(url, {"username": "admin@example.com", "password": "mala"})
        self.client.post(url, {"username": "admin@example.com", "password": PASSWORD})
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)  # sigue fuera: bloqueado

    # ------------------------------------------------------------ datos de otra cuenta
    def test_anonymous_cannot_open_private_pages(self):
        for url in (reverse("web:dashboard"), reverse("web:seasons"), reverse("web:season", args=[2025]),
                    reverse("web:season_export", args=[2025]), reverse("web:loft_export"), reverse("web:search"),
                    reverse("web:pairing"), reverse("web:record_photo", args=[self.record.public_id]),
                    reverse("web:upload_photo", args=[self.pedigree.public_id]), reverse("web:notifications"),
                    reverse("web:case", args=[self.dispute.pk])):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/cuenta/entrar/", response["Location"])

    def test_another_account_cannot_see_my_private_data(self):
        self.client.force_login(self.eve)
        for url in (reverse("web:season", args=[2025]), reverse("web:season_export", args=[2025]),
                    reverse("web:record_review", args=[self.record.public_id]),
                    reverse("web:record_photo", args=[self.record.public_id]),
                    reverse("web:record_wait", args=[self.record.public_id]),
                    reverse("web:upload_review", args=[self.pedigree.public_id]),
                    reverse("web:upload_result", args=[self.pedigree.public_id]),
                    reverse("web:upload_photo", args=[self.pedigree.public_id]),
                    reverse("web:upload_wait", args=[self.pedigree.public_id]),
                    reverse("web:case", args=[self.dispute.pk])):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        export = b"".join(self.client.get(reverse("web:loft_export")).streaming_content).decode()
        self.assertNotIn("BE-25-6100101", export)
        mine = self.client.get(reverse("web:search"), {"mias": "1"})
        self.assertEqual(list(mine.context["page"].object_list), [])
        # La ficha pública sí se ve, pero sin las notas ni la situación privada de Ana.
        page = self.client.get(reverse("web:search"), {"sel": self.young.ring})
        self.assertContains(page, self.young.ring)
        self.assertNotContains(page, "Vendida a Pedro")
        self.assertNotContains(page, "Mis notas")
        self.assertNotContains(self.client.get(reverse("web:pigeon", args=[self.young.ring])), "Vendida a Pedro")

    def test_another_account_cannot_change_my_data(self):
        self.client.force_login(self.eve)
        services.season_for(self.eve, 2025)  # Eve tiene su propio 2025: los ids de Ana no valen en él
        posts = [
            (reverse("web:pair_add_young", args=[2025, self.pair.pk]),
             {f"y{self.pair.pk}-rings": "BE-25-9999999", f"y{self.pair.pk}-attest": "on"}),
            (reverse("web:pair_remove", args=[2025, self.pair.pk]), {}),
            (reverse("web:season_remove_bird", args=[2025, self.entry.pk]), {}),
            (reverse("web:record_discard", args=[self.record.public_id]), {}),
            (reverse("web:record_review", args=[self.record.public_id]), {"attest": "on"}),
            (reverse("web:upload_discard", args=[self.pedigree.public_id]), {}),
            (reverse("web:upload_wait", args=[self.pedigree.public_id]), {}),
        ]
        for url, data in posts:
            self.assertEqual(self.client.post(url, data).status_code, 404, url)
        # Sobre palomas de Ana: no puede corregirlas ni anotarlas.
        self.client.post(reverse("web:pigeon_edit", args=[self.young.ring]), {"name": "Robada", "sex": "H"})
        self.client.post(reverse("web:pigeon_note", args=[self.young.ring]), {"category": "dead", "body": "x"})
        self.client.post(reverse("web:pigeon_back", args=[self.young.ring]))
        self.young.refresh_from_db()
        self.assertEqual(self.young.name, "")
        self.assertEqual(self.young.owner, self.ana)
        self.assertFalse(PigeonNote.objects.filter(user=self.eve).exists())
        self.assertTrue(self.pair.__class__.objects.filter(pk=self.pair.pk).exists())
        self.assertTrue(SeasonBird.objects.filter(pk=self.entry.pk).exists())
        self.record.refresh_from_db()
        self.pedigree.refresh_from_db()
        self.assertEqual((self.record.status, self.pedigree.status), ("read", "read"))
        # Añadir en «su» año una paloma de Ana no le quita la paloma a Ana.
        self.client.post(reverse("web:season_add_bird", args=[2025]),
                         {"ring": self.young.ring, "category": "loft", "attest": "on"})
        self.young.refresh_from_db()
        self.assertEqual(self.young.owner, self.ana)

    def test_profile_fields_cannot_be_changed_through_forms(self):
        self.client.force_login(self.eve)
        self.client.post(reverse("web:notifications"), {"marketing": "on", "status": "active", "is_staff": "on",
                                                        "email": "ana@example.com", "strikes": "0"})
        self.eve.refresh_from_db()
        self.assertEqual((self.eve.email, self.eve.is_staff), ("eve@example.com", False))
