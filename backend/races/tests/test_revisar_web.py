from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from races.models import ResultSource

PAGE = """<html><head><title>Derby Ejemplo · Results</title></head><body>
<a href="/results.php?race=12">Hot Spot 1 results</a> <a href="/news.php">News</a>
<footer><a href="/terms-and-conditions">Terms &amp; Conditions</a> <a href="/privacy">Privacy policy</a>
<a href="https://facebook.com/derby">Facebook</a></footer>
<table><tr><th>Pos</th><th>Fancier</th><th>Ring</th></tr>
<tr><td>1</td><td>A</td><td>BE-26-6100101</td></tr><tr><td>2</td><td>B</td><td>NL-26-1234567</td></tr>
<tr><td>3</td><td>C</td><td>ZA-26-00412</td></tr></table></body></html>"""


@override_settings(SCRAPER_DELAY_SECONDS=0)
class RevisarWebTests(TestCase):
    def setUp(self):
        cache.clear()
        self.robots = "User-agent: *\nCrawl-delay: 10\nDisallow: /admin/\n"
        self.downloads = []
        for target, value in (("races.fetch._download", self.download), ("races.fetch.time.sleep", lambda s: None)):
            patcher = mock.patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def download(self, url, base_url, limit_bytes, jar=None):
        self.downloads.append(url)
        return self.robots if url.endswith("/robots.txt") else PAGE

    def run_command(self, url):
        out = StringIO()
        call_command("revisar_web", url, stdout=out)
        return out.getvalue()

    def test_reports_robots_policies_and_results(self):
        text = self.run_command("https://derby.example.com/results.php")
        self.assertIn("robots.txt: PERMITE leer https://derby.example.com/results.php · pide esperar 10 s", text)
        self.assertIn("IMPORTABLE: la tabla 0 tiene 3 anillas válidas", text)
        self.assertIn("https://derby.example.com/terms-and-conditions  [Terms & Conditions]", text)
        self.assertIn("https://derby.example.com/privacy  [Privacy policy]", text)
        self.assertIn("https://derby.example.com/results.php?race=12  [Hot Spot 1 results]", text)
        self.assertNotIn("facebook", text)
        # Una lectura de robots.txt y una de la página; nada guardado.
        self.assertEqual(self.downloads, ["https://derby.example.com/robots.txt", "https://derby.example.com/results.php"])
        self.assertFalse(ResultSource.objects.exists())

    def test_forbidden_page_is_not_read(self):
        self.robots = "User-agent: *\nDisallow: /results\n"
        text = self.run_command("https://derby.example.com/results.php")
        self.assertIn("NO PERMITE", text)
        self.assertEqual(self.downloads, ["https://derby.example.com/robots.txt"])

    def test_bad_addresses(self):
        with self.assertRaisesMessage(CommandError, "no es válida"):
            self.run_command("derby.example.com")
        with self.assertRaisesMessage(CommandError, "no es válida"):
            self.run_command("http://[mal")
