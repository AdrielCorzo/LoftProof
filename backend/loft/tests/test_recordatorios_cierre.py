"""Recordatorio del cierre de declaraciones: cada semana a quien no subió nada, solo el de una semana antes a quien
ya subió algo, apagado por defecto y con baja propia."""
from datetime import date, timedelta

from django.test import TestCase, override_settings
from django.utils import translation

from accounts.models import User
from loft import reminders
from loft.models import LoftBird
from notify.models import AutoEmail, EmailJob
from pigeons.models import Pigeon, Region

PASSWORD = "paloma-mensajera-77"


class SlotTests(TestCase):
    def test_weekly_until_the_day_before_and_one_week_for_those_with_data(self):
        deadline = date(2027, 8, 1)
        slot = lambda days, data=False, weeks=0: reminders.slot_for(deadline - timedelta(days=days), deadline, data,
                                                                    weeks)
        self.assertEqual((slot(20).kind, slot(20).slot), ("weekly", date(2027, 7, 11)))
        self.assertEqual(slot(14).slot, date(2027, 7, 18))
        self.assertEqual(slot(7).slot, date(2027, 7, 25))
        self.assertEqual((slot(1).kind, slot(1).slot), ("last", date(2027, 7, 31)))
        self.assertIsNone(slot(0))
        self.assertIsNone(slot(20, data=True))
        self.assertEqual((slot(7, data=True).kind, slot(3, data=True).slot), ("one_week", date(2027, 7, 25)))
        self.assertIsNone(slot(1, data=True))
        self.assertIsNone(slot(60, weeks=4))
        self.assertEqual(slot(25, weeks=4).kind, "weekly")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class RunTests(TestCase):
    def setUp(self):
        self.addCleanup(translation.activate, "es")  # la página /en/ deja el inglés activado
        self.us = Region.objects.get(code="us")
        Region.objects.filter(pk=self.us.pk).update(dates_verified=True)
        self.deadline = self.us.deadline(self.us.open_season(date(2027, 3, 1)))
        self.empty = User.objects.create_user("vacio@example.com", PASSWORD, name="Vacío", country="US",
                                              language="en")
        self.full = User.objects.create_user("lleno@example.com", PASSWORD, name="Lleno", country="US")
        LoftBird.objects.create(user=self.full, pigeon=Pigeon.objects.create(ring="US-26-ARPU-5", owner=self.full))
        User.objects.create_user("fuera@example.com", PASSWORD, name="Fuera", country="ZZ")
        User.objects.create_user("org@example.com", PASSWORD, name="Org", country="US", role=User.Role.ORGANIZER)

    def on(self):
        AutoEmail.objects.filter(key=AutoEmail.Key.DEADLINE).update(active=True)

    def test_starts_off(self):
        self.assertEqual(reminders.run(self.deadline - timedelta(days=7)), 0)
        self.assertFalse(EmailJob.objects.exists())

    def test_weekly_for_empty_lofts_and_one_week_for_the_rest(self):
        self.on()
        self.assertEqual(reminders.run(self.deadline - timedelta(days=20)), 1)
        self.assertEqual(reminders.run(self.deadline - timedelta(days=19)), 0)  # misma semana
        job = EmailJob.objects.get()
        self.assertEqual((job.to_email, job.subject),
                         ("vacio@example.com", "20 days left to enter your pairs in United States"))
        self.assertIn("/en/avisos/cierre/baja/", job.unsubscribe_url)
        self.assertEqual(reminders.run(self.deadline - timedelta(days=7)), 2)
        self.assertEqual(set(EmailJob.objects.values_list("to_email", flat=True)),
                         {"vacio@example.com", "lleno@example.com"})
        full = EmailJob.objects.get(to_email="lleno@example.com")
        self.assertEqual(full.subject, "Queda una semana para declarar tus pichones en Estados Unidos")
        self.assertEqual(reminders.run(self.deadline - timedelta(days=1)), 1)  # el último, solo al vacío
        # El día del cierre empieza la cuenta de la temporada siguiente, solo para quien no subió nada.
        self.assertEqual(reminders.run(self.deadline), 1)
        self.assertEqual(EmailJob.objects.filter(to_email="lleno@example.com").count(), 1)

    def test_unverified_dates_send_nothing(self):
        self.on()
        Region.objects.filter(pk=self.us.pk).update(dates_verified=False)
        self.assertEqual(reminders.run(self.deadline - timedelta(days=7)), 0)

    def test_unsubscribe_needs_a_click(self):
        self.on()
        reminders.run(self.deadline - timedelta(days=7))
        url = EmailJob.objects.get(to_email="vacio@example.com").unsubscribe_url.replace("https://loftproof.com", "")
        self.assertContains(self.client.get(url), "Yes, unsubscribe me")
        self.empty.refresh_from_db()
        self.assertTrue(self.empty.deadline_reminders)
        self.client.post(url)
        self.empty.refresh_from_db()
        self.assertFalse(self.empty.deadline_reminders)
        self.assertEqual(self.client.get("/en/avisos/cierre/baja/basura/").status_code, 404)
