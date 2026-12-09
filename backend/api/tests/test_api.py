"""API /api/v1/: sesión con CSRF, CORS, cobros de créditos, palomar, pedigríes y, sobre todo, que ninguna cuenta
vea ni cambie datos de otra."""
import json
from datetime import date

from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from accounts.models import User
from credits import services as credits
from credits.models import CreditTransaction, PigeonAccess
from legal.models import PolicyVersion
from legal.services import accept
from loft import services as loft
from loft.models import LoftBird, Pair, RecordUpload
from notify.models import Notification
from pedigrees.models import Dispute, PedigreeUpload
from pigeons.models import Pigeon
from races.models import Race, Result
from web.tests.test_loft_web import MEDIA
from web.tests.test_web import jpeg_file

PASSWORD = "paloma-mensajera-77"
API = "/api/v1"


def body(response):
    return json.loads(response.content)


class ApiBase(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.ana = User.objects.create_user("ana@example.com", PASSWORD, name="Ana", loft_name="Loft Ana")
        self.eve = User.objects.create_user("eve@example.com", PASSWORD, name="Eve", loft_name="Loft Eve")
        for user in (self.ana, self.eve):
            for kind in PolicyVersion.Kind.values:
                accept(user, PolicyVersion.current(kind))

    def post(self, path, data=None, client=None, method="post"):
        client = client or self.client
        return getattr(client, method)(API + path, data=json.dumps(data or {}), content_type="application/json")

    def family(self):
        """Familia de Ana con resultados: hay información de más que la ficha básica."""
        self.sire = Pigeon.objects.create(ring="BE-20-1000002", sex="M", owner=self.ana)
        self.dam = Pigeon.objects.create(ring="BE-20-1000003", sex="H", owner=self.ana)
        self.bird = Pigeon.objects.create(ring="BE-23-1000004", name="Rayo", sex="M", owner=self.ana,
                                          sire=self.sire, dam=self.dam)
        race = Race.objects.create(name="Derby del Sol", date=date(2025, 9, 1), country="ZA",
                                   tier=Race.Tier.FINAL, field_size=900)
        Result.objects.create(race=race, pigeon=self.bird, rank=3)


@override_settings(EMAIL_VERIFICATION_REQUIRED=False, SIGNUP_OPEN=True)
class SessionTests(ApiBase):
    def setUp(self):
        super().setUp()
        self.csrf_client = Client(enforce_csrf_checks=True)

    def token(self):
        response = self.csrf_client.get(API + "/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        return body(response)["csrf_token"]

    def test_writes_without_csrf_token_get_a_json_403(self):
        response = self.csrf_client.post(API + "/auth/login/", data=json.dumps({"email": "ana@example.com",
                                                                                "password": PASSWORD}),
                                         content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(body(response)["code"], "csrf_failed")

    def test_login_with_csrf_opens_the_session_and_returns_a_new_token(self):
        token = self.token()
        response = self.csrf_client.post(API + "/auth/login/", data=json.dumps({"email": "ANA@example.com",
                                                                                "password": PASSWORD}),
                                         content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        data = body(response)
        self.assertEqual(data["loft_name"], "Loft Ana")
        self.assertTrue(data["csrf_token"])
        self.assertNotIn("password", json.dumps(data))
        me = self.csrf_client.get(API + "/auth/me/")
        self.assertEqual(body(me)["email"], "ana@example.com")
        self.assertEqual(me["Cache-Control"], "private, no-store")

    def test_wrong_password_is_counted_and_blocks_after_the_limit(self):
        for _ in range(5):
            response = self.post("/auth/login/", {"email": "ana@example.com", "password": "mala"})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(body(response)["code"], "invalid_login")
        response = self.post("/auth/login/", {"email": "ana@example.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)

    def test_me_without_session_is_401_not_a_redirect(self):
        response = self.client.get(API + "/auth/me/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(body(response)["code"], "not_authenticated")

    def test_signup_requires_terms_and_attestation(self):
        data = {"email": "new@example.com", "name": "Nuevo", "loft_name": "Loft Nuevo", "country": "US",
                "password": "otra-clave-segura-1", "accept_terms": True}
        response = self.post("/auth/signup/", data)
        self.assertEqual(response.status_code, 400)
        self.assertIn("accept", body(response)["fields"])
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_signup_creates_the_account_with_welcome_credits_and_pays_the_inviter(self):
        data = {"email": "new@example.com", "name": "Nuevo", "loft_name": "Loft Nuevo", "country": "US",
                "password": "otra-clave-segura-1", "accept_terms": True, "attest": True,
                "referral_code": self.ana.referral_code, "credits": 9999, "is_staff": True, "status": "active"}
        rejected = self.post("/auth/signup/", {**data, "role": "admin"})  # no se puede elegir al registrarse
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("role", body(rejected)["fields"])
        response = self.post("/auth/signup/", data)
        self.assertEqual(response.status_code, 201, response.content)
        user = User.objects.get(email="new@example.com")
        self.assertEqual(user.credits, 5)  # los campos que no son del formulario se ignoran
        self.assertFalse(user.is_staff)
        self.assertEqual(body(response)["welcome_credits"], 5)
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.credits, 3)

    def test_password_reset_answers_the_same_for_unknown_emails(self):
        known = self.post("/auth/password/reset/", {"email": "ana@example.com"})
        unknown = self.post("/auth/password/reset/", {"email": "nadie@example.com"})
        self.assertEqual(known.status_code, 200)
        self.assertEqual(body(known), body(unknown))

    def test_pending_policies_block_credits_until_accepted(self):
        self.family()
        policy = PolicyVersion.current(PolicyVersion.Kind.TERMS)
        policy.pk, policy.version, policy.published_at = None, policy.version + 1, policy.published_at
        policy.save()
        self.client.force_login(self.eve)
        credits.add(self.eve, 5, CreditTransaction.Kind.ADMIN, note="prueba")
        response = self.post(f"/pigeons/{self.bird.ring}/unlock/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(body(response)["code"], "policies_pending")
        self.assertEqual(self.post("/auth/policies/accept/", {"accept": True}).status_code, 200)
        self.assertEqual(self.post(f"/pigeons/{self.bird.ring}/unlock/").status_code, 200)

    def test_unknown_api_routes_answer_json(self):
        response = self.client.get(API + "/no-existe/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(body(response)["code"], "not_found")
        self.assertEqual(self.client.delete(API + "/auth/me/").status_code, 405)


@override_settings(API_CORS_ORIGINS=["https://app.loftproof.cloud"])
class CorsTests(ApiBase):
    def test_preflight_from_the_own_app_is_allowed_with_credentials(self):
        response = self.client.options(API + "/auth/login/", HTTP_ORIGIN="https://app.loftproof.cloud",
                                       HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response["Access-Control-Allow-Origin"], "https://app.loftproof.cloud")
        self.assertEqual(response["Access-Control-Allow-Credentials"], "true")
        self.assertIn("X-CSRFToken", response["Access-Control-Allow-Headers"])

    @override_settings(ALLOWED_HOSTS=["loftproof.cloud"], CSRF_TRUSTED_ORIGINS=["https://app.loftproof.cloud"])
    def test_login_from_the_app_subdomain_over_https(self):
        app = Client(enforce_csrf_checks=True, HTTP_HOST="loftproof.cloud")
        origin = {"HTTP_ORIGIN": "https://app.loftproof.cloud", "secure": True}
        token = body(app.get(API + "/auth/csrf/", **origin))["csrf_token"]
        response = app.post(API + "/auth/login/", data=json.dumps({"email": "ana@example.com", "password": PASSWORD}),
                            content_type="application/json", HTTP_X_CSRFTOKEN=token, **origin)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response["Access-Control-Allow-Origin"], "https://app.loftproof.cloud")
        stranger = Client(enforce_csrf_checks=True, HTTP_HOST="loftproof.cloud")
        token = body(stranger.get(API + "/auth/csrf/", secure=True))["csrf_token"]
        forged = stranger.post(API + "/auth/logout/", content_type="application/json", HTTP_X_CSRFTOKEN=token,
                               HTTP_ORIGIN="https://evil.example", secure=True)
        self.assertEqual(forged.status_code, 403)

    def test_other_origins_get_no_cors_headers(self):
        response = self.client.options(API + "/auth/login/", HTTP_ORIGIN="https://evil.example",
                                       HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("Access-Control-Allow-Origin", response)
        get = self.client.get(API + "/regions/", HTTP_ORIGIN="https://evil.example")
        self.assertNotIn("Access-Control-Allow-Origin", get)

    def test_web_pages_never_get_cors_headers(self):
        response = self.client.get("/preguntas/", HTTP_ORIGIN="https://app.loftproof.cloud")
        self.assertNotIn("Access-Control-Allow-Origin", response)


@override_settings(EMAIL_VERIFICATION_REQUIRED=False)
class PublicTests(ApiBase):
    def test_public_endpoints_answer_without_session(self):
        for path in ("/home/", "/regions/", "/ranking/pairs/", "/ranking/young/", "/faq/", "/policies/terms/"):
            response = self.client.get(API + path)
            self.assertEqual(response.status_code, 200, path)

    def test_public_pigeon_card_hides_parents_relatives_and_results(self):
        self.family()
        response = self.client.get(f"{API}/pigeons/{self.bird.ring}/")
        self.assertEqual(response.status_code, 200)
        data = body(response)
        self.assertEqual(data["ring"], self.bird.ring)
        self.assertTrue(data["has_more_info"])
        self.assertFalse(data["unlocked"])
        for hidden in ("sire", "dam", "results", "relatives"):
            self.assertNotIn(hidden, data)
        self.assertNotIn("ana@example.com", response.content.decode())

    def test_ring_written_another_way_finds_the_same_pigeon(self):
        self.family()
        response = self.client.get(f"{API}/pigeons/be 23 1000004/")
        self.assertEqual(body(response)["ring"], self.bird.ring)

    def test_api_is_not_crawled_and_bad_cursors_are_rejected(self):
        self.assertIn("Disallow: /api/", self.client.get("/robots.txt").content.decode())
        self.assertEqual(self.client.get(f"{API}/ranking/pairs/?cursor=%%%").status_code, 400)
        far = self.client.get(f"{API}/ranking/pairs/?cursor=cDk5OTk")  # página 9999: se queda en la última permitida
        self.assertEqual(far.status_code, 200)
        self.assertIsNone(body(far)["next"])

    def test_unknown_pigeon_says_we_do_not_have_it(self):
        response = self.client.get(f"{API}/pigeons/XX-99-123/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(body(response)["code"], "pigeon_not_found")

    def test_search_needs_a_session_and_filters(self):
        self.assertEqual(self.client.get(f"{API}/pigeons/?q=BE").status_code, 401)
        self.family()
        self.client.force_login(self.eve)
        self.assertEqual(body(self.client.get(f"{API}/pigeons/"))["results"], [])
        found = body(self.client.get(f"{API}/pigeons/?q=Rayo"))["results"]
        self.assertEqual([p["ring"] for p in found], [self.bird.ring])


@override_settings(EMAIL_VERIFICATION_REQUIRED=False)
class CreditTests(ApiBase):
    def setUp(self):
        super().setUp()
        self.family()
        self.client.force_login(self.eve)

    def test_full_info_is_locked_until_paid(self):
        response = self.client.get(f"{API}/pigeons/{self.bird.ring}/full/")
        self.assertEqual(response.status_code, 402)
        self.assertEqual(body(response)["code"], "locked")
        self.assertEqual(self.client.get(f"{API}/pigeons/{self.bird.ring}/pedigree/").status_code, 402)

    def test_unlock_without_credits_charges_nothing(self):
        response = self.post(f"/pigeons/{self.bird.ring}/unlock/")
        self.assertEqual(response.status_code, 402)
        self.assertEqual(body(response)["code"], "not_enough_credits")
        self.assertFalse(PigeonAccess.objects.filter(user=self.eve).exists())

    def test_unlock_charges_one_credit_once(self):
        credits.add(self.eve, 5, CreditTransaction.Kind.ADMIN, note="prueba")
        first = body(self.post(f"/pigeons/{self.bird.ring}/unlock/"))
        second = body(self.post(f"/pigeons/{self.bird.ring}/unlock/"))
        self.assertEqual((first["charged"], first["balance"]), (1, 4))
        self.assertEqual((second["charged"], second["balance"]), (0, 4))
        full = body(self.client.get(f"{API}/pigeons/{self.bird.ring}/full/"))
        self.assertEqual(full["sire"]["ring"], self.sire.ring)
        self.assertEqual(full["results"][0]["rank"], 3)
        self.assertIsNone(full["in_my_loft"])

    def test_pigeon_without_more_info_is_never_charged(self):
        lonely = Pigeon.objects.create(ring="BE-23-1999999", owner=self.ana)
        credits.add(self.eve, 5, CreditTransaction.Kind.ADMIN, note="prueba")
        response = self.post(f"/pigeons/{lonely.ring}/unlock/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(body(response)["code"], "no_more_info")
        self.eve.refresh_from_db()
        self.assertEqual(self.eve.credits, 5)

    def test_owner_sees_everything_for_free(self):
        self.client.force_login(self.ana)
        self.assertEqual(body(self.post(f"/pigeons/{self.bird.ring}/unlock/"))["charged"], 0)
        self.assertEqual(self.client.get(f"{API}/pigeons/{self.bird.ring}/full/").status_code, 200)

    def test_pedigree_pdf_charges_three_and_returns_the_pdf(self):
        credits.add(self.eve, 5, CreditTransaction.Kind.ADMIN, note="prueba")
        response = self.post(f"/pigeons/{self.bird.ring}/pedigree/pdf/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertEqual(response["X-Credits-Charged"], "3")
        code = response["X-Verification-Code"]
        self.eve.refresh_from_db()
        self.assertEqual(self.eve.credits, 2)
        verify = body(self.client.get(f"{API}/verify/{code}/"))
        self.assertTrue(verify["valid"])
        again = self.post(f"/pigeons/{self.bird.ring}/pedigree/pdf/")
        self.assertEqual(again["X-Credits-Charged"], "0")  # volver a bajarlo pronto es gratis

    def test_checkout_without_stripe_says_how_to_get_credits(self):
        response = self.post("/credits/checkout/", {"credits": 5})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(body(response)["code"], "payments_unavailable")

    def test_credits_page_lists_only_my_movements(self):
        credits.add(self.ana, 7, CreditTransaction.Kind.ADMIN, note="de Ana")
        credits.add(self.eve, 2, CreditTransaction.Kind.ADMIN, note="de Eve")
        data = body(self.client.get(f"{API}/credits/"))
        self.assertEqual(data["balance"], 2)
        self.assertEqual([m["note"] for m in data["results"]], ["de Eve"])


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_VERIFICATION_REQUIRED=False)
class AccessTests(ApiBase):
    """Eve intenta leer y cambiar los datos de Ana con los identificadores de Ana."""

    def setUp(self):
        super().setUp()
        self.season = loft.season_for(self.ana, 2025)
        self.pair, _ = loft.add_pair(self.season, 1, "BE-21-6040011", "BE-21-6040055")
        self.entry, _ = loft.add_youngster(self.pair, "BE-25-6100101")
        self.young = self.entry.pigeon
        loft.add_note(self.ana, self.young, "sold", "Vendida a Pedro por 500")
        self.record = RecordUpload(user=self.ana, season=self.season, data={"pairs": [], "birds": [{"ring": "CU-24-1"}]})
        self.record.photo.save("r.jpg", ContentFile(jpeg_file().read()), save=True)
        self.upload = PedigreeUpload(user=self.ana, root={"ring": "BE-25-6100101"})
        self.upload.photo.save("p.jpg", ContentFile(jpeg_file().read()), save=True)
        self.dispute = Dispute.objects.create(upload=self.upload, pigeon=self.young, position="S",
                                              declared_ring="BE-21-0000001", kind="disp", issues=[])
        Notification.objects.create(user=self.ana, title="Aviso privado de Ana")
        loft.season_for(self.eve, 2025)
        self.client.force_login(self.eve)

    def test_eve_cannot_read_anything_of_ana(self):
        for path in (
            f"/loft/seasons/{self.season.year + 1}/",
            f"/loft/records/{self.record.public_id}/",
            f"/loft/records/{self.record.public_id}/photo/",
            f"/pedigrees/uploads/{self.upload.public_id}/",
            f"/pedigrees/uploads/{self.upload.public_id}/photo/",
            f"/disputes/{self.dispute.pk}/",
            f"/pigeons/{self.young.ring}/photo/",
            f"/pigeons/{self.young.ring}/notes/",
        ):
            response = self.client.get(API + path)
            self.assertEqual(response.status_code, 404, path)
        own_season = body(self.client.get(f"{API}/loft/seasons/2025/"))
        self.assertEqual(own_season["results"], [])  # su 2025, no el de Ana
        self.assertNotIn("Pedro", self.client.get(f"{API}/pigeons/{self.young.ring}/").content.decode())
        self.assertEqual(body(self.client.get(f"{API}/notifications/"))["results"], [])
        self.assertEqual(body(self.client.get(f"{API}/disputes/"))["results"], [])
        history = body(self.client.get(f"{API}/loft/history/"))["results"]
        self.assertEqual(history, [])

    def test_eve_cannot_change_anything_of_ana(self):
        ana_pair = f"/loft/seasons/2025/pairs/{self.pair.pk}/"
        self.assertEqual(self.post(ana_pair, method="delete").status_code, 404)
        self.assertEqual(self.post(ana_pair + "young/", {"rings": ["BE-25-6100102"], "attest": True}).status_code, 404)
        self.assertEqual(self.post(f"/loft/seasons/2025/birds/{self.entry.pk}/", method="delete").status_code, 404)
        self.assertEqual(self.post(f"/loft/records/{self.record.public_id}/discard/").status_code, 404)
        self.assertEqual(self.post(f"/pedigrees/uploads/{self.upload.public_id}/discard/").status_code, 404)
        self.assertEqual(self.post(f"/disputes/{self.dispute.pk}/messages/", {"body": "hola"}).status_code, 404)
        self.assertEqual(self.post(f"/disputes/{self.dispute.pk}/actions/", {"action": "withdraw"}).status_code, 404)
        self.assertEqual(self.post(f"/pigeons/{self.young.ring}/notes/", {"category": "lost"}).status_code, 403)
        edit = self.post(f"/pigeons/{self.young.ring}/edit/", {"name": "Robada"}, method="patch")
        self.assertEqual(edit.status_code, 403)
        self.assertEqual(self.post(f"/pigeons/{self.young.ring}/back-in-loft/").status_code, 404)
        notice = Notification.objects.get(user=self.ana)
        self.post("/notifications/read/", {"ids": [notice.pk]})
        notice.refresh_from_db()
        self.assertIsNone(notice.read_at)
        self.assertTrue(Pair.objects.filter(pk=self.pair.pk).exists())
        self.record.refresh_from_db()
        self.upload.refresh_from_db()
        self.assertEqual(self.record.status, RecordUpload.Status.READ)
        self.assertNotEqual(self.upload.status, PedigreeUpload.Status.DISCARDED)
        self.young.refresh_from_db()
        self.assertEqual(self.young.name, "")

    def test_ana_sees_her_own_data(self):
        self.client.force_login(self.ana)
        season = body(self.client.get(f"{API}/loft/seasons/2025/"))
        self.assertEqual(season["results"][0]["young"][0]["pigeon"]["ring"], self.young.ring)
        notes = body(self.client.get(f"{API}/pigeons/{self.young.ring}/notes/"))["results"]
        self.assertEqual(notes[0]["category"], "sold")
        dispute = body(self.client.get(f"{API}/disputes/{self.dispute.pk}/"))
        self.assertEqual(dispute["role"], "uploader")
        self.assertIn("withdraw", dispute["actions"])
        self.assertEqual(self.client.get(f"{API}/loft/records/{self.record.public_id}/photo/").status_code, 200)


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_VERIFICATION_REQUIRED=False)
class LoftTests(ApiBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.ana)

    def test_season_pair_and_youngsters(self):
        self.assertEqual(self.post("/loft/seasons/", {"year": 2026}).status_code, 201)
        missing = self.post("/loft/seasons/2026/pairs/", {"sire": "BE-21-6040011", "dam": "BE-21-6040055"})
        self.assertEqual(missing.status_code, 400)
        self.assertIn("attest", body(missing)["fields"])
        created = self.post("/loft/seasons/2026/pairs/", {"sire": "BE 21 6040011", "dam": "BE 21 6040055",
                                                         "attest": True})
        self.assertEqual(created.status_code, 201, created.content)
        pair = body(created)
        self.assertEqual(pair["number"], 1)
        young = self.post(f"/loft/seasons/2026/pairs/{pair['id']}/young/",
                          {"rings": "BE-26-1, BE-26-2", "attest": True})
        self.assertEqual(young.status_code, 201, young.content)
        self.assertEqual(len(body(young)["added"]), 2)
        season = body(self.client.get(f"{API}/loft/seasons/2026/"))
        self.assertEqual(season["counts"]["young"], 2)
        self.assertEqual(len(season["results"][0]["young"]), 2)
        tab = body(self.client.get(f"{API}/loft/seasons/2026/?tab=young"))
        self.assertEqual({row["loft_status"] for row in tab["results"]}, {"active"})
        self.assertEqual(len(body(self.client.get(f"{API}/loft/history/"))["results"]), 4)

    def test_blocked_account_cannot_write(self):
        self.ana.status = User.Status.REVIEW
        self.ana.save(update_fields=["status"])
        response = self.post("/loft/seasons/", {"year": 2026})
        self.assertEqual(response.status_code, 423)
        self.assertEqual(body(response)["code"], "account_review")

    def test_record_photo_confirm_saves_all_or_nothing(self):
        season = loft.season_for(self.ana, 2025)
        record = RecordUpload.objects.create(user=self.ana, season=season, status=RecordUpload.Status.READ,
                                             data={"pairs": [{"no": "3", "sire": "BE-21-1", "dam": "BE-21-2",
                                                              "young": ["BE-25-10"]}], "birds": []})
        detail = body(self.client.get(f"{API}/loft/records/{record.public_id}/"))
        self.assertEqual(detail["data"]["pairs"][0]["number"], 3)
        rows = {"pairs": [{"number": 3, "sire": "BE-21-1", "dam": "BE-21-2", "young": ["BE-25-10"]}],
                "birds": [{"ring": "BE-21-1", "category": "loft"}]}
        self.assertEqual(self.post(f"/loft/records/{record.public_id}/confirm/", rows).status_code, 400)
        saved = self.post(f"/loft/records/{record.public_id}/confirm/", {**rows, "birds": [], "attest": True})
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(body(saved)["saved"], {"pairs": 1, "young": 1, "birds": 0})
        record.refresh_from_db()
        self.assertEqual(record.status, RecordUpload.Status.SAVED)


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_VERIFICATION_REQUIRED=False)
class PedigreeTests(ApiBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.ana)

    def test_manual_pedigree_review_and_save_with_loft_choice(self):
        created = self.post("/pedigrees/uploads/", {"manual": True})
        self.assertEqual(created.status_code, 201)
        upload_id = body(created)["id"]
        self.assertEqual(len(body(created)["nodes"]), 14)
        review = {"ring": "BE-25-6100101", "name": "Storm Jr", "sex": "M",
                  "nodes": {"S": {"ring": "BE-21-6040011", "name": "Storm"}, "D": {"ring": "BE-21-6040055"}}}
        self.assertEqual(self.post(f"/pedigrees/uploads/{upload_id}/review/", review).status_code, 400)
        reviewed = self.post(f"/pedigrees/uploads/{upload_id}/review/", {**review, "attest": True})
        self.assertEqual(reviewed.status_code, 200, reviewed.content)
        data = body(reviewed)
        self.assertEqual(data["status"], "verified")
        positions = {row["position"] for row in data["loft_choices"]}
        self.assertTrue({"root", "S", "D"} <= positions)
        saved = self.post(f"/pedigrees/uploads/{upload_id}/save/", {"loft_positions": ["root", "S"]})
        self.assertEqual(saved.status_code, 201, saved.content)
        self.assertEqual(body(saved)["pigeon"]["ring"], "BE-25-6100101")
        in_loft = set(LoftBird.objects.filter(user=self.ana).values_list("pigeon__ring", flat=True))
        self.assertEqual(in_loft, {"BE-25-6100101", "BE-21-6040011"})  # la madre no se marcó

    def test_cannot_register_a_ring_owned_by_another_loft(self):
        Pigeon.objects.create(ring="BE-25-6100101", owner=self.eve)
        upload = body(self.post("/pedigrees/uploads/", {"manual": True}))["id"]
        response = self.post(f"/pedigrees/uploads/{upload}/review/", {
            "ring": "BE-25-6100101", "nodes": {"S": {"ring": "BE-21-6040011"}}, "attest": True})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(body(response)["code"], "ring_taken")

    def test_photo_upload_needs_a_photo(self):
        response = self.client.post(f"{API}/pedigrees/uploads/", {})
        self.assertEqual(response.status_code, 400)
        self.assertIn("photo", body(response)["fields"])
