import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings

from races import fetch
from races.models import Race, ResultSource
from races.outline import outline, verdict

BASE = "https://derby.example.com"
URL = f"{BASE}/results.php?opt=1"

RESULTS_PAGE = """<html><head><title>Final Race 2026 – Results</title>
<script src="/js/jquery.min.js"></script></head><body>
<table><tr><td><a href="index.php">Home</a></td><td><a href="/news.php">News</a></td></tr></table>
<a href="results.php?race=12">Hot Spot 3</a> <a href="results.php?race=12">Hot Spot 3 (otra vez)</a>
<a href="https://facebook.com/derby">Facebook</a> <a href="#top">Arriba</a> <a href="mailto:a@b.c">Email</a>
<form action="results.php" method="post">
  <input type="hidden" name="opt" value="1"><input type="password" name="clave">
  <select name="season"><option value="14">2025<option value="15" selected>2026</select>
</form>
<table>
  <tr><th>Pos.</th><th>Owner</th><th>Ring No.</th><th>Speed</th></tr>
  <tr><td>1</td><td>Van Roy Duiven</td><td>BE 2025 6100101</td><td>1520,3</td></tr>
  <tr><td>2</td><td>Loft Sanabria</td><td>CU-25-0412</td><td>1511,0</td></tr>
  <tr><td>3</td><td>De Vos</td><td>NL-25-1234567</td><td>1499,9</td></tr>
  <tr><td>4</td><td>De Vos</td><td>SIN-ANILLA</td><td>1450,0</td></tr>
</table></body></html>"""

JS_PAGE = """<html><head><title>Live results</title></head><body>
<ul><li onclick="changeSeason(15)">2026</li></ul>
<table><tr><th>Event</th><th>Date</th><th>Status</th></tr><tr><td>No Results.</td></tr></table>
<iframe src="https://live.otra-web.com/race/77"></iframe>
<script>$.getJSON('ajax/race_results.php?race=' + id, draw); var logo = "img/logo.png";</script>
</body></html>"""


class OutlineTests(SimpleTestCase):
    def test_page_with_a_results_table(self):
        found = outline(RESULTS_PAGE, URL, BASE)
        self.assertEqual(found.title, "Final Race 2026 – Results")
        best = found.best_table
        self.assertEqual((best.index, best.rows, best.rings), (1, 4, 3))
        self.assertEqual(best.columns, {"rank": 0, "loft": 1, "ring": 2})
        self.assertEqual(best.sample[0], ["1", "Van Roy Duiven", "BE 2025 6100101", "1520,3"])
        self.assertTrue(verdict(found).startswith("IMPORTABLE: la tabla 1 tiene 3 anillas válidas en 4 filas"))
        # Enlaces: sin repetidos, absolutos, solo de la misma web y primero los de resultados.
        self.assertEqual(found.links[0], (f"{BASE}/results.php?race=12", "Hot Spot 3"))
        self.assertEqual({href for href, _ in found.links},
                         {f"{BASE}/results.php?race=12", f"{BASE}/index.php", f"{BASE}/news.php"})
        self.assertEqual(found.other_sites, 1)
        self.assertEqual(found.selects, [{"name": "season", "form": f"{BASE}/results.php",
                                          "options": [("14", "2025"), ("15", "2026")]}])
        self.assertEqual(found.forms, [{"action": f"{BASE}/results.php", "method": "POST",
                                        "fields": ["opt=1", "season"]}])
        self.assertEqual(found.scripts, [f"{BASE}/js/jquery.min.js"])

    def test_page_filled_in_by_javascript(self):
        found = outline(JS_PAGE, URL, BASE)
        self.assertIsNone(found.best_table)
        self.assertEqual(found.frames, ["https://live.otra-web.com/race/77"])
        self.assertEqual(found.data_urls, [f"{BASE}/ajax/race_results.php?race="])
        self.assertEqual(found.actions, ["<li onclick> changeSeason(15)"])
        text = verdict(found)
        self.assertTrue(text.startswith("NO IMPORTABLE TODAVÍA"))
        self.assertIn("iframe", text)
        self.assertIn("JavaScript", text)

    def test_broken_html_does_not_crash(self):
        found = outline("<table><tr><td>1<td>BE-25-6100101</table><a href='http://[mal'>x</a><select><option>", URL, BASE)
        self.assertIsNone(found.best_table)
        self.assertEqual(verdict(found), "NO IMPORTABLE TODAVÍA: ninguna tabla del HTML trae anillas. "
                                         "Pistas: no se ve de dónde salen los datos.")


class InspeccionarFuenteTests(TestCase):
    def setUp(self):
        self.source = ResultSource.objects.create(name="Derby Ejemplo", base_url=BASE,
                                                  permission=Race.Permission.ALLOWED, enabled=True)

    def run_command(self, **options):
        out = StringIO()
        call_command("inspeccionar_fuente", fuente=self.source.pk, stdout=out, **options)
        return out.getvalue()

    def test_prints_what_the_page_has_and_imports_nothing(self):
        with mock.patch.object(fetch, "fetch", return_value=RESULTS_PAGE) as fetcher:
            text = self.run_command(url=URL)
        fetcher.assert_called_once_with(URL, BASE)
        self.assertIn("IMPORTABLE: la tabla 1", text)
        self.assertIn("cabecera: Pos. | Owner | Ring No. | Speed", text)
        self.assertIn(f"* {BASE}/results.php?race=12  [Hot Spot 3]", text)
        self.assertIn("15 = 2026", text)
        self.assertNotIn("clave", text)
        self.assertFalse(Race.objects.exists())

    def test_inactive_or_forbidden_sources_are_not_read(self):
        for change in ({"enabled": False}, {"permission": Race.Permission.NOT_ALLOWED}):
            ResultSource.objects.filter(pk=self.source.pk).update(enabled=True, permission=Race.Permission.ALLOWED)
            ResultSource.objects.filter(pk=self.source.pk).update(**change)
            with mock.patch.object(fetch, "fetch") as fetcher, self.assertRaises(CommandError):
                self.run_command()
            fetcher.assert_not_called()

    def test_robots_or_other_site_is_reported_not_crashed(self):
        with mock.patch.object(fetch, "fetch", side_effect=fetch.Blocked("El robots.txt de la web no permite leer esta página.")):
            with self.assertRaisesMessage(CommandError, "robots.txt"):
                self.run_command()
        with self.assertRaisesMessage(CommandError, "no es del dominio"):
            self.run_command(url="https://evil.example.org/x")

    def test_save_keeps_a_private_copy(self):
        with tempfile.TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            with mock.patch.object(fetch, "fetch", return_value=JS_PAGE):
                text = self.run_command(guardar=True)
            saved = list(Path(folder, "inspecciones", "derby.example.com").glob("*.html"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0].read_text(encoding="utf-8"), JS_PAGE)
            self.assertIn("NO IMPORTABLE TODAVÍA", text)
