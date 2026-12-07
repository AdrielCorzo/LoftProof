from django.conf import settings
from django.db import connection
from django.test import override_settings, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import User
from ledger.models import LedgerEntry
from pigeons.models import Pigeon
from races.models import Race, Result


class ViewsTests(TestCase):
    def test_home_and_health(self):
        self.assertContains(self.client.get("/"), "LoftProof")
        response = self.client.get("/healthz")
        self.assertEqual(response.json(), {"ok": True, "db": True})

    def test_admin_lives_on_configured_path(self):
        response = self.client.get("/" + settings.ADMIN_URL)
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response["Location"])


class AdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin@example.com", "clave-admin-12345", name="Admin")
        self.client.force_login(self.admin)
        self.race = Race.objects.create(name="Gran Derby", date="2025-11-22", country="PR", tier="final", field_size=2000,
                                        permission="allowed", source_status="imported")
        self.pigeon = Pigeon.objects.create(ring="BE-25-6100101", name="Storm Jr", owner_label="Van Roy Duiven")
        Result.objects.create(race=self.race, pigeon=self.pigeon, rank=3)

    def test_every_changelist_and_add_page_loads(self):
        for model in ("accounts/user", "pigeons/pigeon", "pigeons/breedingdeclaration", "races/race", "races/result",
                      "ledger/ledgerentry", "legal/policyversion", "legal/policyacceptance"):
            app, name = model.split("/")
            with self.subTest(model=model):
                self.assertEqual(self.client.get(reverse(f"admin:{app}_{name}_changelist")).status_code, 200)
                self.assertEqual(self.client.get(reverse(f"admin:{app}_{name}_changelist") + "?q=be").status_code, 200)

    def test_search_by_printed_ring(self):
        url = reverse("admin:pigeons_pigeon_changelist")
        response = self.client.get(url, {"q": "BE 2025 6100101"})
        self.assertContains(response, "Storm Jr")
        response = self.client.get(reverse("admin:races_result_changelist"), {"q": "be256100101"})
        self.assertContains(response, "BE-25-6100101")

    def test_admin_change_is_sealed_in_ledger(self):
        url = reverse("admin:pigeons_pigeon_change", args=[self.pigeon.pk])
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        data = {
            "ring": "BE-25-6100101", "name": "Storm Junior", "sex": "M", "year": "2025", "country": "BE",
            "owner": "", "owner_label": "Van Roy Duiven", "sire": "", "dam": "", "link_status": "pending",
            "attested_by": "", "attested_at_0": "", "attested_at_1": "", "attested_terms_version": "",
            "ring_aliases-TOTAL_FORMS": "0", "ring_aliases-INITIAL_FORMS": "0", "ring_aliases-MIN_NUM_FORMS": "0",
            "ring_aliases-MAX_NUM_FORMS": "1000",
            "results-TOTAL_FORMS": "1", "results-INITIAL_FORMS": "1", "results-MIN_NUM_FORMS": "0",
            "results-MAX_NUM_FORMS": "1000", "results-0-id": str(self.pigeon.results.first().pk),
            "results-0-pigeon": str(self.pigeon.pk), "results-0-race": str(self.race.pk), "results-0-rank": "3",
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302, response.content[:2000])
        entry = LedgerEntry.objects.filter(action="admin.change").latest("id")
        self.assertIn("name", entry.data["fields"])
        self.assertIn("Storm Junior", entry.summary)
        self.pigeon.refresh_from_db()
        self.assertGreater(self.pigeon.score, 50)

    def test_verify_chain_button(self):
        response = self.client.get(reverse("admin:ledger_ledgerentry_verify"), follow=True)
        self.assertContains(response, "Registro íntegro")

    def test_ledger_is_read_only_in_admin(self):
        self.assertEqual(self.client.get(reverse("admin:ledger_ledgerentry_add")).status_code, 403)

    def test_ring_search_uses_trigram_index(self):
        with connection.cursor() as cursor:
            cursor.execute("SET enable_seqscan = off")
            cursor.execute(
                "EXPLAIN SELECT id FROM pigeons_pigeon WHERE UPPER(ring::text) LIKE UPPER(%s)", ["%6100%"]
            )
            plan = "\n".join(row[0] for row in cursor.fetchall())
            cursor.execute("SET enable_seqscan = on")
        self.assertIn("pigeon_ring_trgm", plan)

    def test_big_tables_use_estimated_count(self):
        from core.admin_mixins import EstimatedCountPaginator

        old = EstimatedCountPaginator.ESTIMATE_ABOVE
        EstimatedCountPaginator.ESTIMATE_ABOVE = -1
        try:
            with connection.cursor() as cursor:
                cursor.execute("ANALYZE pigeons_pigeon")
            with CaptureQueriesContext(connection) as ctx:
                response = self.client.get(reverse("admin:pigeons_pigeon_changelist"))
        finally:
            EstimatedCountPaginator.ESTIMATE_ABOVE = old
        self.assertEqual(response.status_code, 200)
        plain_counts = [q["sql"] for q in ctx.captured_queries
                        if "COUNT(" in q["sql"].upper() and "pigeons_pigeon" in q["sql"] and "WHERE" not in q["sql"].upper()]
        self.assertEqual(plain_counts, [])

    def test_changelist_does_not_count_whole_table(self):
        url = reverse("admin:pigeons_pigeon_changelist")
        with CaptureQueriesContext(connection) as ctx:
            self.client.get(url, {"q": "storm"})
        counts = [q["sql"] for q in ctx.captured_queries if "COUNT(" in q["sql"].upper()]
        self.assertTrue(all("WHERE" in sql.upper() for sql in counts), counts)


class AdminHomeTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin@example.com", "clave-admin-12345", name="Admin")

    def test_home_is_grouped_and_every_model_has_a_category(self):
        from django.contrib import admin

        from core.admin_categories import CATEGORIES

        self.client.force_login(self.admin)
        page = self.client.get(reverse("admin:index"))
        self.assertEqual(page.status_code, 200)
        for title in ("Revisión", "Palomas y pedigríes", "Carreras y resultados", "Cuentas", "Políticas",
                      "Registro y seguridad", "Pendiente", "Disputas abiertas", "Verificar la cadena", "Próximamente"):
            self.assertContains(page, title)
        self.assertNotContains(page, 'id="lp-otros"')
        listed = {key for c in CATEGORIES for key, _ in c.models}
        registered = {f"{m._meta.app_label}.{m.__name__}" for m in admin.site._registry}
        self.assertEqual(registered - listed, set(), "Añade estos modelos a core/admin_categories.py")
        self.assertEqual(listed - registered, set(), "Categorías con modelos que no existen")

    def test_sidebar_uses_categories_on_inner_pages(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("admin:pigeons_pigeon_changelist"))
        self.assertContains(page, "lp-group")
        self.assertContains(page, "admin_loftproof/admin.css")
        self.assertEqual(self.client.get(reverse("admin:app_list", args=["pigeons"])).status_code, 200)

    @override_settings(ADMIN_SUPERUSER_ONLY=False)
    def test_limited_staff_sees_only_their_part(self):
        from django.contrib.auth.models import Permission

        staff = User.objects.create_user("mod@example.com", "clave-mod-12345", name="Mod", is_staff=True)
        staff.user_permissions.add(*Permission.objects.filter(content_type__app_label="pedigrees"))
        self.client.force_login(staff)
        page = self.client.get(reverse("admin:index"))
        self.assertContains(page, "Disputas abiertas")
        self.assertNotContains(page, 'id="lp-cuentas"')
        self.assertNotContains(page, "Verificar la cadena")
        self.assertNotContains(page, "Próximamente")
        self.assertContains(page, "Acceso por permisos")
