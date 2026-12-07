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
        self.assertEqual(vf.config["crawl"]["season_field"], "seasonId")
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
        self.assertEqual(ResultSource.objects.count(), 3)
        self.assertFalse(ResultSource.objects.filter(enabled=True).exists())

    def test_conserva_lo_cambiado_en_el_panel(self):
        run(sin_red=True)
        vf = ResultSource.objects.get(base_url="https://www.victoriafallswcpr.com")
        vf.config = {**vf.config, "table": 1}
        vf.save()
        run(sin_red=True)
        vf.refresh_from_db()
        self.assertEqual((vf.config["table"], vf.config["crawl"]["country"]), (1, "ZW"))

    def test_sin_red_usa_la_revision_guardada(self):
        run(sin_red=True)
        self.assertTrue(ResultSource.objects.get(base_url="https://www.victoriafallswcpr.com").enabled)


class ArchivarPoliticasTests(TestCase):
    def test_guarda_copia_y_huella(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp, self.settings(MEDIA_ROOT=tmp), \
                mock.patch.object(fetch, "_get", return_value="User-agent: *\nDisallow:\n"), \
                mock.patch.object(fetch, "robots_allows", return_value=True):
            call_command("archivar_politicas", stdout=StringIO())
            indices = list(Path(tmp).glob("politicas_fuentes/*/*/indice.json"))
            self.assertEqual(len(indices), 3)
            data = json.loads(indices[0].read_text())
            self.assertTrue(all("sha256" in f for f in data["archivos"]))

    def test_error_de_red_no_rompe(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp, self.settings(MEDIA_ROOT=tmp), \
                mock.patch.object(fetch, "_get", side_effect=fetch.FetchError("sin red")), \
                mock.patch.object(fetch, "robots_allows", return_value=True):
            call_command("archivar_politicas", stdout=StringIO())
