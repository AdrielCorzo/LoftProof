import json
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.admin_dashboard import backup_status
from ledger.models import LedgerEntry
from legal.models import PolicyVersion
from legal.services import accept
from loft import services
from loft.services import LoftError
from pigeons.models import Pigeon


class BackupStatusTests(TestCase):
    def write(self, **data):
        path = Path(tempfile.mkdtemp()) / "status.json"
        path.write_text(json.dumps(data))
        return path

    def test_states(self):
        now = timezone.now()
        fresh = self.write(status="ok", finished_at=(now - timedelta(hours=5)).isoformat(), message="ok", remote=True)
        with override_settings(BACKUP_STATUS_FILE=str(fresh)):
            item = backup_status(now)
            self.assertEqual((item["n"], item["alert"], item["hint"]), ("5 h", False, "Fuera del servidor"))
        old = self.write(status="ok", finished_at=(now - timedelta(hours=50)).isoformat(), message="ok")
        with override_settings(BACKUP_STATUS_FILE=str(old)):
            self.assertTrue(backup_status(now)["alert"])
        failed = self.write(status="error", finished_at=now.isoformat(), message="Poco espacio en disco")
        with override_settings(BACKUP_STATUS_FILE=str(failed)):
            item = backup_status(now)
            self.assertTrue(item["alert"])
            self.assertIn("espacio", item["hint"])
        with override_settings(BACKUP_STATUS_FILE="/nonexistent/x.json", DEBUG=False):
            self.assertTrue(backup_status(now)["alert"])
        with override_settings(BACKUP_STATUS_FILE="/nonexistent/x.json", DEBUG=True):
            self.assertIsNone(backup_status(now))


class HeadersAndErrorPagesTests(TestCase):
    def test_security_headers(self):
        response = self.client.get("/")
        self.assertIn("script-src 'self'", response["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])
        self.assertIn("camera=()", response["Permissions-Policy"])

    @override_settings(DEBUG=False)
    def test_friendly_404(self):
        response = self.client.get("/esto-no-existe/")
        self.assertContains(response, "Esta página no existe", status_code=404)

    @override_settings(DEBUG=False)
    def test_500_page_renders_without_context(self):
        from web.views import server_error

        response = server_error(None)
        self.assertEqual(response.status_code, 500)
        self.assertIn("Algo falló", response.content.decode())

    def test_csrf_failure_page(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post(reverse("web:login"), {"username": "a@b.com", "password": "x"})
        self.assertContains(response, "El formulario caducó", status_code=403)


class LimitsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana")
        Pigeon.objects.create(ring="BE-25-6100101")

    @override_settings(SEARCHES_PER_USER_PER_HOUR=2)
    def test_search_is_limited_per_account(self):
        self.client.force_login(self.user)
        for _ in range(2):
            self.assertEqual(self.client.get(reverse("web:search"), {"q": "6100"}).status_code, 200)
        response = self.client.get(reverse("web:search"), {"q": "6100"})
        self.assertContains(response, "muchas búsquedas", status_code=429)
        self.assertEqual(self.client.get(reverse("web:search")).status_code, 200)  # la página vacía sí abre

    @override_settings(PIGEON_PAGES_PER_IP_PER_HOUR=1)
    def test_public_pigeon_pages_limited_without_account(self):
        url = reverse("web:pigeon", args=["BE-25-6100101"])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 429)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 200)


@override_settings(EMAIL_VERIFICATION_REQUIRED=False)
class EditAndExportTests(TestCase):
    def setUp(self):
        call_command("cargar_politicas", verbosity=0)
        self.user = User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana", loft_name="Loft Ana")
        for kind in PolicyVersion.Kind.values:
            accept(self.user, PolicyVersion.current(kind))
        self.client.force_login(self.user)
        self.season = services.season_for(self.user, 2025)
        self.pair, _ = services.add_pair(self.season, 1, "BE-21-6040011", "BE-21-6040055")
        self.young = services.add_youngster(self.pair, "BE-25-6100101")[0].pigeon

    def test_owner_edits_name_and_sex_with_rules(self):
        url = reverse("web:pigeon_edit", args=[self.young.ring])
        self.client.post(url, {"name": "Rayo", "sex": "H"})
        self.young.refresh_from_db()
        self.assertEqual((self.young.name, self.young.sex), ("Rayo", "H"))
        self.assertTrue(LedgerEntry.objects.filter(action="pigeon.edit").exists())
        with self.assertRaises(LoftError):
            services.edit_pigeon(self.user, self.pair.sire, name="Storm", sex="H")  # ya es padre
        services.edit_pigeon(self.user, self.pair.sire, name="Storm", sex="M")
        other = User.objects.create_user("eve@example.com", "paloma-mensajera-77", name="Eve")
        with self.assertRaises(LoftError):
            services.edit_pigeon(other, self.young, name="Robada", sex="H")

    def test_pigeon_page_shows_relatives_and_edit_for_owner(self):
        response = self.client.get(reverse("web:pigeon", args=[self.pair.sire.ring]))
        self.assertContains(response, "con vínculo verificado (1)")
        self.assertContains(response, "BE-25-6100101")
        self.assertContains(response, "Corregir nombre o sexo")
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("web:pigeon", args=[self.pair.sire.ring])), "Corregir nombre")

    def test_csv_exports(self):
        services.edit_pigeon(self.user, self.young, name="=HYPERLINK(\"x\")", sex="")
        services.add_note(self.user, self.young, "sold", "")
        body = b"".join(self.client.get(reverse("web:season_export", args=[2025])).streaming_content).decode("utf-8-sig")
        lines = body.strip().splitlines()
        self.assertTrue(lines[0].startswith("Año del palomar"))
        self.assertEqual(len(lines), 4)
        self.assertIn("'=HYPERLINK", body)  # no se ejecuta como fórmula al abrirlo
        self.assertIn("Vendida", body)
        self.assertIn("Macho", body)
        body = b"".join(self.client.get(reverse("web:loft_export")).streaming_content).decode("utf-8-sig")
        self.assertIn("BE-21-6040011", body)
        self.assertIn("2025", body)
        intruder = User.objects.create_user("eve@example.com", "paloma-mensajera-77", name="Eve")
        self.client.force_login(intruder)
        self.assertEqual(self.client.get(reverse("web:season_export", args=[2025])).status_code, 404)
        body = b"".join(self.client.get(reverse("web:loft_export")).streaming_content).decode("utf-8-sig")
        self.assertNotIn("BE-21-6040011", body)
