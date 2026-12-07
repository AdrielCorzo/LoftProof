from datetime import date
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings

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


def row(event, day, ident, km="320km"):
    return (f"<tr><td>{event}</td><td>{day}</td><td>Plumtree 81 km</td><td>{km}</td><td>Completed</td><td>"
            f"<a href='results.php?opt=5&id={ident}'>Basketing</a> <a href='results.php?opt=1&id={ident}'>Results</a> "
            f"<a href='results.php?opt=3&raceid={ident}'>Prizes</a></td></tr>")


SEASON = {
    "15": [row("Training Flight 11", "2026-05-20", 1118, "81km"), row("ACTIVATION RACE", "2026-04-07", 1093, "100km"),
           row("Race 8 - HOTSPOT 5", "2026-09-12", 1130), row("Race 9", "26 September 2026", 1135, "250 miles"),
           row("Race 7", "2026-09-05", 1127, "160km"), row("Pre-Final", "2026-10-31", 1140),
           row("Race 12 - FINAL", "2026-11-21", 1145, "517 km"), row("Race 10 - HOTSPOT 6", "TBA", 1138),
           row("Race 11", "2026-10-10", 1139, "TBA")],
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
                 "Semi Final": None, "Ace Pigeon": None, "Entrenamiento 4": "training", "Race 7": "club",
                 "Race 8 - HOTSPOT 5": "hotspot", "Race 12 - FINAL": "final", "ACTIVATION RACE": "club",
                 "Carrera 3": "club"}
        for name, tier in cases.items():
            self.assertEqual(crawl.classify(name), tier, name)

    def test_dates_in_several_formats(self):
        for text, day in (("2026-05-20", date(2026, 5, 20)), ("20/05/2026", date(2026, 5, 20)),
                          ("20 May 2026", date(2026, 5, 20)), ("Sat 26 September 2026", date(2026, 9, 26)),
                          ("May 20, 2026", date(2026, 5, 20)), ("20-May-2026", date(2026, 5, 20)),
                          ("2026-05-20 07:30:00", date(2026, 5, 20)), ("TBA", None), ("81km", None)):
            self.assertEqual(crawl.read_date(text), day, text)

    def test_distances(self):
        for text, km in (("81km", "81.0"), ("350,5 km", "350.5"), ("150 miles", "241.4"), ("200 mi", "321.9"),
                         ("517 Kilometers", "517.0"), ("TBA", None), ("5 mins", None), ("2026-05-20", None)):
            self.assertEqual(crawl.read_distance(text), Decimal(km) if km else None, text)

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
        summary = [(e.name, e.tier, e.day, e.distance_km, e.state) for e in events]
        self.assertEqual(summary, [
            ("Training Flight 11", "training", date(2026, 5, 20), Decimal("81.0"), "training"),
            ("ACTIVATION RACE", "club", date(2026, 4, 7), Decimal("100.0"), "short"),
            ("Race 8 - HOTSPOT 5", "hotspot", date(2026, 9, 12), Decimal("320.0"), "new"),
            ("Race 9", "club", date(2026, 9, 26), Decimal("402.3"), "new"),
            ("Race 7", "club", date(2026, 9, 5), Decimal("160.0"), "short"),   # 100 millas = 160,9 km
            ("Pre-Final", None, date(2026, 10, 31), Decimal("320.0"), "unknown"),
            ("Race 12 - FINAL", "final", date(2026, 11, 21), Decimal("517.0"), "new"),
            ("Race 10 - HOTSPOT 6", "hotspot", None, Decimal("320.0"), "no_date"),
            ("Race 11", "club", date(2026, 10, 10), None, "no_distance"),
        ])
        self.assertEqual(events[2].url, f"{BASE}/results.php?opt=1&id=1130")
        self.assertEqual(events[2].season, "2026")
        chosen = f"{BASE}/results.php?opt=1&seasonToken={TOKEN}&seasonId=15"
        self.assertEqual([url for url, _ in self.site.calls], [LIST, chosen])
        self.assertEqual(len({id(jar) for _, jar in self.site.calls}), 1)

    def test_without_header_the_last_distance_counts(self):
        page = ("<table><tr><td>Race 4</td><td>2026-05-02</td><td>Plumtree 81 km</td><td>300km</td>"
                "<td><a href='results.php?opt=1&id=7'>Results</a></td></tr></table>")
        event, = crawl.season_events(page, LIST, "opt=1&id=", "2026")
        self.assertEqual(event.distance_km, Decimal("300.0"))

    def test_all_seasons(self):
        events = crawl.discover(self.source, None, fetcher=self.site)
        self.assertEqual({e.season for e in events}, {"2025", "2026"})
        self.assertEqual(len(self.site.calls), 4)  # la lista y una página por temporada

    def test_queue_once_and_import(self):
        events = crawl.discover(self.source, ["15"], fetcher=self.site)
        jobs = crawl.queue(self.source, events)
        self.assertEqual([(j.race_name, j.tier, j.country, j.distance_km) for j in jobs], [
            ("Victoria Falls 2026 · Race 8 - HOTSPOT 5", "hotspot", "ZW", Decimal("320.0")),
            ("Victoria Falls 2026 · Race 9", "club", "ZW", Decimal("402.3")),
            ("Victoria Falls 2026 · Race 12 - FINAL", "final", "ZW", Decimal("517.0")),
        ])
        # Volver a buscar no repite nada.
        again = crawl.discover(self.source, ["15"], fetcher=self.site)
        self.assertEqual(crawl.queue(self.source, again), [])
        self.assertEqual({e.state for e in again if e.state not in ("training", "short", "unknown", "no_date",
                                                                      "no_distance")}, {"queued"})

        final = ImportJob.objects.get(race_name__endswith="FINAL")
        job = run_job(final, fetcher=lambda url, base: RESULTS)
        self.assertEqual(job.status, ImportJob.Status.DONE, job.error)
        race = Race.objects.get()
        self.assertEqual((race.field_size, race.tier, race.date, race.country, race.distance_km),
                         (1728, "final", date(2026, 11, 21), "ZW", Decimal("517.0")))
        self.assertEqual((job.stats["results"], job.stats["new_pigeons"]), (3, 3))
        imported = crawl.discover(self.source, ["15"], fetcher=self.site)
        self.assertEqual(next(e for e in imported if e.name == "Race 12 - FINAL").state, "imported")

    @override_settings(RACE_MIN_DISTANCE_KM=300)
    def test_minimum_distance_is_a_setting(self):
        events = crawl.discover(self.source, ["15"], fetcher=self.site)
        self.assertEqual(next(e for e in events if e.name == "Race 8 - HOTSPOT 5").state, "new")
        self.assertEqual(next(e for e in events if e.name == "Race 9").state, "new")
        with self.settings(RACE_MIN_DISTANCE_KM=450):
            events = crawl.discover(self.source, ["15"], fetcher=self.site)
        self.assertEqual([e.name for e in events if e.state == "new"], ["Race 12 - FINAL"])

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
        self.assertIn("Temporada 2026: 9 eventos con resultados · 3 nuevas · 1 entrenamientos y 2 de 100 millas "
                      "o menos (no se importan)", text)
        self.assertIn("+ 2026-09-12  Race 8 - HOTSPOT 5  [Hot spot · 320 km]", text)
        self.assertIn("+ 2026-09-26  Race 9  [Club · 402,3 km]", text)
        self.assertIn("? 2026-10-31  Pre-Final  [— · 320 km]  · no se sabe si es carrera", text)
        self.assertIn("! sin fecha    Race 10 - HOTSPOT 6  [Hot spot · 320 km]  · no se leyó la fecha", text)
        self.assertIn("! 2026-10-10  Race 11  [Club · ¿km?]  · no se leyó la distancia", text)
        self.assertNotIn("Training", text)
        self.assertNotIn("ACTIVATION", text)
        self.assertNotIn("Race 7 ", text)
        self.assertIn("Simulación: 3 carreras", text)
        self.assertFalse(ImportJob.objects.exists())

    def test_queue(self):
        text = self.run_command(temporada=["15"], encolar=True)
        self.assertIn("3 carreras puestas en cola", text)
        self.assertEqual(ImportJob.objects.filter(status=ImportJob.Status.QUEUED).count(), 3)
        self.assertIn("= 2026-11-21  Race 12 - FINAL  [Final de derby · 517 km]  · ya en cola",
                      self.run_command(temporada=["15"]))

    def test_reimport_puts_done_races_back_in_the_queue(self):
        self.run_command(temporada=["15"], encolar=True)
        ImportJob.objects.update(status=ImportJob.Status.DONE)
        text = self.run_command(temporada=["15"], reimportar=True)
        self.assertIn("3 carreras ya importadas vuelven a la cola", text)
        self.assertEqual(ImportJob.objects.filter(status=ImportJob.Status.QUEUED).count(), 3)
        self.assertEqual(ImportJob.objects.count(), 3)  # no se duplican

    def test_blocked_or_unconfigured_sources(self):
        self.source.config = {}
        self.source.save()
        with self.assertRaisesMessage(CommandError, "configuración de rastreo"):
            self.run_command(todas=True)
        self.source.enabled = False
        self.source.save()
        with self.assertRaisesMessage(CommandError, "desactivada"):
            self.run_command(todas=True)
