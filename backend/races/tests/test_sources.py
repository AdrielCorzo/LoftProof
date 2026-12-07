from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase

from races import fetch
from races.models import Race, ResultSource


def run(**kw):
    out = StringIO()
    call_command("cargar_fuentes", stdout=out, **kw)
    return out.getvalue()


class CargarFuentesTests(TestCase):
    def test_activa_solo_si_robots_permite(self):
        with mock.patch.object(fetch, "robots_allows", return_value=True):
            run()
        vf = ResultSource.objects.get(base_url="https://www.victoriafallswcpr.com")
        self.assertTrue(vf.enabled)
        self.assertEqual(vf.permission, Race.Permission.ALLOWED)
        self.assertIn("2026-12-06", vf.permission_note)
        avi = ResultSource.objects.get(base_url="https://derby.avirings.com")
        self.assertFalse(avi.enabled)  # sin revisar a fondo: nunca se activa sola

    def test_robots_prohibe_desactiva(self):
        with mock.patch.object(fetch, "robots_allows", return_value=False):
            run()
        self.assertFalse(ResultSource.objects.get(base_url="https://www.victoriafallswcpr.com").enabled)

    def test_error_de_red_desactiva_y_es_repetible(self):
        with mock.patch.object(fetch, "robots_allows", side_effect=fetch.FetchError("sin red")):
            run()
            run()
        self.assertEqual(ResultSource.objects.count(), 2)
        self.assertFalse(ResultSource.objects.filter(enabled=True).exists())

    def test_sin_red_usa_la_revision_guardada(self):
        run(sin_red=True)
        self.assertTrue(ResultSource.objects.get(base_url="https://www.victoriafallswcpr.com").enabled)
