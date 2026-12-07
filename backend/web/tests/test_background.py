from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from legal.models import PolicyVersion
from legal.services import accept
from loft import services
from loft.models import RecordUpload
from pedigrees.models import PedigreeUpload
from web.tests.test_loft_web import MEDIA, READ_OK, photo
from web.tests.test_web import fake_reader, jpeg_file


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_VERIFICATION_REQUIRED=False, AI_BACKGROUND=True)
class BackgroundReadingTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("cargar_politicas", verbosity=0)
        self.user = User.objects.create_user("ana@example.com", "paloma-mensajera-77", name="Ana", loft_name="Loft Ana")
        for kind in PolicyVersion.Kind.values:
            accept(self.user, PolicyVersion.current(kind))
        self.client.force_login(self.user)

    def work(self):
        call_command("procesar_lecturas", "--una-vez", stdout=open("/dev/null", "w"))

    @mock.patch("pedigrees.processing.read_image", side_effect=fake_reader)
    def test_pedigree_is_read_in_background(self, reader):
        response = self.client.post(reverse("web:upload_start"), {"photo": jpeg_file()})
        upload = PedigreeUpload.objects.get()
        self.assertRedirects(response, reverse("web:upload_wait", args=[upload.public_id]))
        reader.assert_not_called()  # la petición web no espera a la IA
        self.assertEqual(upload.status, "queued")
        page = self.client.get(reverse("web:upload_wait", args=[upload.public_id]))
        self.assertContains(page, "Leyendo la foto")
        self.assertContains(page, 'http-equiv="refresh"')
        self.assertEqual(self.client.get(reverse("web:upload_review", args=[upload.public_id])).status_code, 302)
        self.work()
        upload.refresh_from_db()
        self.assertEqual((upload.status, upload.root["ring"]), ("read", "BE-25-6100101"))
        response = self.client.get(reverse("web:upload_wait", args=[upload.public_id]))
        self.assertRedirects(response, reverse("web:upload_review", args=[upload.public_id]))
        self.assertEqual(services.ai_reads_left(self.user), 9)

    def test_tired_of_waiting_continues_by_hand(self):
        self.client.post(reverse("web:upload_start"), {"photo": jpeg_file()})
        upload = PedigreeUpload.objects.get()
        response = self.client.post(reverse("web:upload_wait", args=[upload.public_id]))
        self.assertRedirects(response, reverse("web:upload_review", args=[upload.public_id]))
        with mock.patch("pedigrees.processing.read_image") as reader:
            self.work()
            reader.assert_not_called()  # el lector ya no la toca

    @mock.patch("loft.processing.read_records", return_value=READ_OK)
    def test_records_are_read_in_background(self, reader):
        services.season_for(self.user, 2025)
        response = self.client.post(reverse("web:record_upload", args=[2025]), {"photo": photo()})
        upload = RecordUpload.objects.get()
        self.assertRedirects(response, reverse("web:record_wait", args=[upload.public_id]))
        self.work()
        response = self.client.get(reverse("web:record_wait", args=[upload.public_id]))
        self.assertRedirects(response, reverse("web:record_review", args=[upload.public_id]))

    @mock.patch("loft.processing.read_records", return_value=(False, "glare", {"pairs": [], "birds": []},
                                                             READ_OK[3]))
    def test_background_rejection_asks_for_another_photo(self, reader):
        services.season_for(self.user, 2025)
        self.client.post(reverse("web:record_upload", args=[2025]), {"photo": photo()})
        upload = RecordUpload.objects.get()
        self.work()
        response = self.client.get(reverse("web:record_wait", args=[upload.public_id]))
        self.assertRedirects(response, reverse("web:record_upload", args=[2025]))

    def test_other_users_cannot_watch_my_reading(self):
        self.client.post(reverse("web:upload_start"), {"photo": jpeg_file()})
        upload = PedigreeUpload.objects.get()
        other = User.objects.create_user("eve@example.com", "paloma-mensajera-77", name="Eve")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("web:upload_wait", args=[upload.public_id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("web:upload_wait", args=[upload.public_id])).status_code, 404)
