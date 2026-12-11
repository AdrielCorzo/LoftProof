"""La página «Actividad» de una cuenta en el panel y el registro de búsquedas."""
from datetime import timedelta

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import activity
from accounts.models import SearchLog, SecurityEvent, User, normalize_phone
from credits import services
from credits.models import CreditTransaction
from ledger.services import append
from legal.models import PolicyVersion
from legal.services import accept
from pigeons.models import Pigeon

PASSWORD = "paloma-mensajera-77"


@override_settings(EMAIL_VERIFICATION_REQUIRED=False)
class ActivityBase(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.admin = User.objects.create_superuser("admin@example.com", PASSWORD, name="Admin")
        self.ana = User.objects.create_user("ana@example.com", PASSWORD, name="Ana", loft_name="Loft Ana")
        self.bob = User.objects.create_user("bob@example.com", PASSWORD, name="Bob", loft_name="Loft Bob")
        for user in (self.ana, self.bob):
            for kind in PolicyVersion.Kind.values:
                accept(user, PolicyVersion.current(kind))
        self.bird = Pigeon.objects.create(ring="BE-23-1000004", name="Rayo", sex="M", owner=self.ana)
        self.url = reverse("admin:accounts_user_activity", args=[self.bob.pk])


class PhoneTests(TestCase):
    def test_phone_is_stored_as_digits_with_its_prefix(self):
        self.assertEqual(normalize_phone(" +1 (305) 555-0100 "), "+13055550100")
        self.assertEqual(normalize_phone("305.555.0100"), "3055550100")
        self.assertEqual(normalize_phone("sin teléfono"), "")


class SearchLogTests(ActivityBase):
    def test_web_search_is_logged_once_per_search(self):
        self.client.force_login(self.bob)
        url = reverse("web:search")
        self.client.get(url)  # abrir el buscador sin buscar no anota nada
        self.assertEqual(SearchLog.objects.count(), 0)
        self.client.get(url, {"q": "rayo", "pais": "BE"})
        self.client.get(url, {"q": "rayo", "pais": "BE", "p": "2"})  # la página 2 es la misma búsqueda
        log = SearchLog.objects.get()
        self.assertEqual((log.user, log.query, log.source), (self.bob, "rayo", "web"))
        self.assertTrue(log.filters)
        self.client.get(url, {"q": "rayo", "sel": "BE-23-1000004"})
        self.assertEqual(SearchLog.objects.latest("id").selected, "BE-23-1000004")

    def test_api_search_is_logged(self):
        self.client.force_login(self.bob)
        self.client.get("/api/v1/pigeons/")  # sin filtros no hay búsqueda
        self.assertEqual(SearchLog.objects.count(), 0)
        self.assertEqual(self.client.get("/api/v1/pigeons/", {"q": "rayo"}).status_code, 200)
        log = SearchLog.objects.get()
        self.assertEqual((log.user, log.query, log.source), (self.bob, "rayo", "api"))

    def test_anonymous_and_empty_searches_are_not_logged(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertIsNone(activity.log_search(AnonymousUser(), query="rayo"))
        self.assertIsNone(activity.log_search(self.bob, query="   "))
        self.assertEqual(SearchLog.objects.count(), 0)

    def test_long_text_is_cut_instead_of_failing(self):
        log = activity.log_search(self.bob, query="x" * 500, filters="y" * 500, selected="z" * 80)
        self.assertEqual((len(log.query), len(log.filters), len(log.selected)), (200, 300, 40))

    @override_settings(SEARCH_LOG_DAYS=365)
    def test_old_searches_are_purged(self):
        old = activity.log_search(self.bob, query="vieja")
        SearchLog.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=366))
        activity.log_search(self.bob, query="nueva")
        call_command("limpiar_busquedas", verbosity=0)
        self.assertEqual(list(SearchLog.objects.values_list("query", flat=True)), ["nueva"])


class ActivityPageTests(ActivityBase):
    def fill(self):
        """Bob añade una paloma, busca, recibe créditos del admin y tiene un evento de seguridad."""
        append(action="loft.register", actor=self.bob, object_type="pigeons.Pigeon", object_id="1",
               summary="Loft Bob añadió BE-24-7777777 a su palomar")
        activity.log_search(self.bob, query="rayo veloz", filters="Bélgica", selected="BE-23-1000004")
        services.add(self.bob, 10, CreditTransaction.Kind.ADMIN, note="Pago por Zelle", by=self.admin)
        services.spend(self.bob, 1, CreditTransaction.Kind.LOOKUP, note="BE-23-1000004", pigeon=self.bird)
        SecurityEvent.objects.create(user=self.bob, kind=SecurityEvent.Kind.BAD_IMAGE, detail="foto de un gato")
        append(action="loft.register", actor=self.ana, object_type="pigeons.Pigeon", object_id="2",
               summary="Loft Ana añadió ALGO-SOLO-DE-ANA")
        activity.log_search(self.ana, query="busqueda de ana")

    def test_only_the_admin_sees_it(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)  # sin sesión: a la entrada del panel
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(self.url).status_code, 302)  # un criador no entra al panel
        with override_settings(ADMIN_SUPERUSER_ONLY=False):
            mod = User.objects.create_user("mod@example.com", PASSWORD, name="Mod", is_staff=True)
            self.client.force_login(mod)
            self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_shows_everything_the_account_did_and_nothing_from_others(self):
        self.fill()
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        for text in ("Añadió una paloma", "BE-24-7777777", "Buscó palomas", "rayo veloz", "abrió BE-23-1000004",
                     "Ajuste del administrador", "+10 créditos", "Pago por Zelle", "Ver toda la información de una paloma",
                     "Foto que no es un pedigrí", "foto de un gato", "9 créditos"):
            self.assertContains(response, text)
        for text in ("ALGO-SOLO-DE-ANA", "busqueda de ana"):
            self.assertNotContains(response, text)
        # El ajuste del administrador sale una vez (como movimiento), no repetido desde el registro encadenado.
        self.assertEqual(response.content.decode().count("Pago por Zelle"), 1)

    def test_tabs_filter_by_kind(self):
        self.fill()
        self.client.force_login(self.admin)
        searches = self.client.get(self.url, {"ver": "busquedas"})
        self.assertContains(searches, "rayo veloz")
        self.assertNotContains(searches, "Pago por Zelle")
        credits = self.client.get(self.url, {"ver": "creditos"})
        self.assertContains(credits, "Pago por Zelle")
        self.assertNotContains(credits, "rayo veloz")
        birds = self.client.get(self.url, {"ver": "palomas"})
        self.assertContains(birds, "BE-24-7777777")
        self.assertNotContains(birds, "foto de un gato")
        self.assertContains(self.client.get(self.url, {"ver": "cuenta"}), "foto de un gato")
        self.assertEqual(self.client.get(self.url, {"ver": "<script>", "antes": "no-es-fecha"}).status_code, 200)

    def test_older_pages_follow_without_gaps_or_repeats(self):
        for n in range(activity.PAGE + 30):
            activity.log_search(self.bob, query=f"busqueda-{n:03d}")
        first, following = activity.timeline(self.bob)
        self.assertEqual(len(first), activity.PAGE)
        self.assertIsNotNone(following)
        second, end = activity.timeline(self.bob, before=following)
        self.assertIsNone(end)
        seen = [row["detail"] for row in first + second]
        self.assertEqual(len(seen), len(set(seen)))
        # +1: aceptar las políticas en setUp también es actividad de la cuenta (sale del registro encadenado).
        self.assertGreaterEqual(len(seen), activity.PAGE + 30)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.url), "Ver actividad más antigua")

    def test_page_changes_nothing(self):
        self.fill()
        self.client.force_login(self.admin)
        before = (SearchLog.objects.count(), CreditTransaction.objects.count(), self.bob.credits)
        self.client.post(self.url, {"credits": "500"})
        self.client.get(self.url)
        self.bob.refresh_from_db()
        self.assertEqual((SearchLog.objects.count(), CreditTransaction.objects.count(), self.bob.credits), before)

    def test_search_log_list_is_read_only(self):
        log = activity.log_search(self.bob, query="rayo veloz")
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("admin:accounts_searchlog_changelist")), "rayo veloz")
        self.assertEqual(self.client.get(reverse("admin:accounts_searchlog_add")).status_code, 403)
        self.client.post(reverse("admin:accounts_searchlog_delete", args=[log.pk]), {"post": "yes"})
        self.assertTrue(SearchLog.objects.filter(pk=log.pk).exists())
