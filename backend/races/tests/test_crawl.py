from datetime import date
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from races import crawl, fetch
from races.ingest import run_job
from races.models import ImportJob, Race, ResultSource
from races.parse import field_size_hint

BASE = "https://www.victoriafallswcpr.com"
LIST = f"{BASE}/results.php?opt=1"
TOKEN = "188f436c4fd101b164142bdf812b715b"

FORM = f"""<form action="results.php" method="get">
<input type="hidden" name="opt" value="1"><input type="hidden" name="seasonToken" value="{TOKEN}">
<select name="seasonId"><option value="14">Season 2025<option value="15">Season 2026<option value="16" selected>* Season 2027
</select></form>"""


def row(event, day, ident):
    return (f"<tr><td>{event}</td><td>{day}</td><td>Plumtree</td><td>81km</td><td>Completed</td><td>"
            f"<a href='results.php?opt=5&id={ident}'>Basketing</a> <a href='results.php?opt=1&id={ident}'>Results</a> "
            f"<a href='results.php?opt=3&raceid={ident}'>Prizes</a></td></tr>")


SEASON = {
    "15": [row("Training Flight 11", "2026-05-20", 1118), row("Hot Spot 1", "2026-09-12", 1130),
           row("Hot Spot 2", "26 September 2026", 1135), row("Pre-Final", "2026-10-31", 1140),
           row("Final Race", "2026-11-21", 1145), row("Hot Spot 3", "TBA", 1138)],
    "14": [row("Final Race", "22/11/2025", 1001)],
    "16": [],
}


def season_page(value):
    rows = "".join(SEASON[value]) or "<tr><td>No Results.</td></tr>"
    return (f"<html><body>{FORM}<table><tr><th>Event</th><th>Date</th><th>Liberation</th><th>Distance</th>"
            f"<th>Status</th><th></th></tr>{rows}</table></body></html>")


RESULTS = """<html><body><h3>Final Race</h3><p>Release: 2026-11-21 07:30:00 · Distance: 517km</p>
<table><tr><td>Basketed</td><td>1,728</td><td>Arrived</td><td>1725</td></tr></table>
<table><thead><tr><th>Country</th><th>Rank</th><th>Fancier</th><th>Ring #</th><th>Pigeon</th><th>Status</th>
<th>Competitions</th><th>Speed</th><th>Arrival</th></tr></thead>
<tr><td><img alt="Turkey"> Turkey</td><td>1</td><td>Cagla &amp; Ezgi</td><td>ZA25 PPK 1412</td><td></td>
<td>PAID / ACTIVE</td><td>Elite</td><td>1599.7261</td><td>2026-11-21 08:20:38</td></tr>
<tr><td>Belgium</td><td>2</td><td>Quintina Pigeons</td><td>BE 25-4012646</td><td></td><td>PAID / ACTIVE</td>
<td>SUPER ACE</td><td>1598.9051</td><td>2026-11-21 08:20:39</td></tr>
<tr><td></td><td>3</td><td>UNPAID</td><td></td><td></td><td>UNPAID</td><td></td><td>1590.2101</td><td></td></tr>
<tr><td>United Kingdom</td><td>4</td><td>Team Bagillt</td><td>GB 25-D-10333</td><td></td><td>PAID / ACTIVE</td>
<td>Elite</td><td>1598.0744</td><td>2026-11-21 08:20:41</td></tr>
</table></body></html>"""


class FakeSite:
    """La web recuerda la temporada en la sesión: sin la cookie (jar) siempre enseña la 2027."""

    def __init__(self):
        self.calls = []

    def __call__(self, url, base_url, jar=None):
        self.calls.append((url, jar))
        if "opt=1&id=" in url:
            return RESULTS
        chosen = url.split("seasonId=")[-1] if "seasonId=" in url and jar is not None else "16"
        return season_page(chosen)


class ClassifyTests(SimpleTestCase):
    def test_only_races_count(self):
        cases = {"Training Flight 11": "training", "Toss 3": "training", "Hot Spot 1": "hotspot", "HS 2": "hotspot",
                 "Hot-Spot Race 3": "hotspot", "Final Race": "final", "FINAL": "final", "Pre-Final": None,
                 "Semi Final": None, "Ace Pigeon": None, "Entrenamiento 4": "training"}
        for name, tier in cases.items():
            self.assertEqual(crawl.classify(name), tier, name)

    def test_dates_in_several_formats(self):
        for text, day in (("2026-05-20", date(2026, 5, 20)), ("20/05/2026", date(2026, 5, 20)),
                          ("20 May 2026", date(2026, 5, 20)), ("Sat 26 September 2026", date(2026, 9, 26)),
                          ("May 20, 2026", date(2026, 5, 20)), ("20-May-2026", date(2026, 5, 20)),
                          ("2026-05-20 07:30:00", date(2026, 5, 20)), ("TBA", None), ("81km", None)):
            self.assertEqual(crawl.read_date(text), day, text)

    def test_basketed_birds(self):
        self.assertEqual(field_size_hint(RESULTS), 1728)
        self.assertEqual(field_size_hint("<p>Basketed: 1728. Arrived: 1725</p>"), 1728)
        self.assertEqual(field_size_hint("<b>Enjauladas</b> 940"), 940)
        self.assertIsNone(field_size_hint("<a>Basketing</a> Entries 2027 open"))


class DiscoverTests(TestCase):
    def setUp(self):
        self.source = ResultSource.objects.create(
            name="Victoria Falls World Challenge Pigeon Race", base_url=BASE, permission=Race.Permission.ALLOWED,
            enabled=True, config={"crawl": {"list_url": LIST, "season_field": "seasonId", "results_href": "opt=1&id=",
                                            "country": "zw", "race_prefix": "Victoria Falls"}})
        self.site = FakeSite()

    def test_finds_races_of_a_season_in_one_session(self):
        events = crawl.discover(self.source, ["15"], fetcher=self.site)
        summary = [(e.name, e.tier, e.day, e.state) for e in events]
        self.assertEqual(summary, [
            ("Training Flight 11", "training", date(2026, 5, 20), "training"),
            ("Hot Spot 1", "hotspot", date(2026, 9, 12), "new"),
            ("Hot Spot 2", "hotspot", date(2026, 9, 26), "new"),
            ("Pre-Final", None, date(2026, 10, 31), "unknown"),
            ("Final Race", "final", date(2026, 11, 21), "new"),
            ("Hot Spot 3", "hotspot", None, "no_date"),
        ])
        self.assertEqual(events[1].url, f"{BASE}/results.php?opt=1&id=1130")
        self.assertEqual(events[1].season, "2026")
        chosen = f"{BASE}/results.php?opt=1&seasonToken={TOKEN}&seasonId=15"
        self.assertEqual([url for url, _ in self.site.calls], [LIST, chosen])
        self.assertEqual(len({id(jar) for _, jar in self.site.calls}), 1)

    def test_all_seasons(self):
        events = crawl.discover(self.source, None, fetcher=self.site)
        self.assertEqual({e.season for e in events}, {"2025", "2026"})
        self.assertEqual(len(self.site.calls), 4)  # la lista y una página por temporada

    def test_queue_once_and_import(self):
        events = crawl.discover(self.source, ["15"], fetcher=self.site)
        jobs = crawl.queue(self.source, events)
        self.assertEqual([(j.race_name, j.tier, j.country) for j in jobs], [
            ("Victoria Falls 2026 · Hot Spot 1", "hotspot", "ZW"),
            ("Victoria Falls 2026 · Hot Spot 2", "hotspot", "ZW"),
            ("Victoria Falls 2026 · Final Race", "final", "ZW"),
        ])
        # Volver a buscar no repite nada.
        again = crawl.discover(self.source, ["15"], fetcher=self.site)
        self.assertEqual(crawl.queue(self.source, again), [])
        self.assertEqual({e.state for e in again if e.tier in ("final", "hotspot") and e.day}, {"queued"})

        final = ImportJob.objects.get(race_name__endswith="Final Race")
        job = run_job(final, fetcher=lambda url, base: RESULTS)
        self.assertEqual(job.status, ImportJob.Status.DONE, job.error)
        race = Race.objects.get()
        self.assertEqual((race.field_size, race.tier, race.date, race.country), (1728, "final", date(2026, 11, 21), "ZW"))
        self.assertEqual((job.stats["results"], job.stats["new_pigeons"]), (3, 3))
        imported = crawl.discover(self.source, ["15"], fetcher=self.site)
        self.assertEqual(next(e for e in imported if e.name == "Final Race").state, "imported")

    def test_missing_settings_are_explained(self):
        self.source.config = {}
        self.source.save()
        with self.assertRaisesMessage(ValueError, "list_url"):
            crawl.discover(self.source, ["15"], fetcher=self.site)


class RastrearFuenteTests(TestCase):
    def setUp(self):
        self.source = ResultSource.objects.create(
            name="Victoria Falls", base_url=BASE, permission=Race.Permission.ALLOWED, enabled=True,
            config={"crawl": {"list_url": LIST, "season_field": "seasonId", "results_href": "opt=1&id=",
                              "country": "ZW"}})

    def run_command(self, **options):
        out = StringIO()
        with mock.patch.object(fetch, "fetch", side_effect=FakeSite()):
            call_command("rastrear_fuente", fuente=self.source.pk, stdout=out, **options)
        return out.getvalue()

    def test_lists_seasons(self):
        text = self.run_command()
        self.assertIn("  15 = Season 2026", text)
        self.assertFalse(ImportJob.objects.exists())

    def test_simulation_saves_nothing(self):
        text = self.run_command(temporada=["15"])
        self.assertIn("Temporada 2026: 6 eventos con resultados · 3 nuevas · 1 entrenamientos", text)
        self.assertIn("+ 2026-09-12  Hot Spot 1  [Hot spot]", text)
        self.assertIn("? 2026-10-31  Pre-Final  [—]  · no se sabe si es carrera", text)
        self.assertIn("! sin fecha    Hot Spot 3  [Hot spot]  · no se leyó la fecha", text)
        self.assertNotIn("Training", text)
        self.assertIn("Simulación: 3 carreras", text)
        self.assertFalse(ImportJob.objects.exists())

    def test_queue(self):
        text = self.run_command(temporada=["15"], encolar=True)
        self.assertIn("3 carreras puestas en cola", text)
        self.assertEqual(ImportJob.objects.filter(status=ImportJob.Status.QUEUED).count(), 3)
        self.assertIn("= 2026-11-21  Final Race  [Final de derby]  · ya en cola", self.run_command(temporada=["15"]))

    def test_blocked_or_unconfigured_sources(self):
        self.source.config = {}
        self.source.save()
        with self.assertRaisesMessage(CommandError, "configuración de rastreo"):
            self.run_command(todas=True)
        self.source.enabled = False
        self.source.save()
        with self.assertRaisesMessage(CommandError, "desactivada"):
            self.run_command(todas=True)
