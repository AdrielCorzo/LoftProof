from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from races import fetch
from races.management.commands.rastrear_activas import latest_seasons
from races.models import ImportJob, Race, ResultSource
from races.tests.test_crawl import BASE, LIST, FakeSite

CRAWL = {"crawl": {"list_url": LIST, "season_field": "seasonId", "results_href": "opt=1&id=", "country": "ZW"}}


class LatestSeasonsTests(SimpleTestCase):
    def test_numeric_values_pick_the_highest(self):
        options = [("16", "* Season 2027"), ("14", "Season 2025"), ("15", "Season 2026")]
        self.assertEqual(latest_seasons(options, 2), ["16", "15"])

    def test_other_values_pick_the_last_ones(self):
        options = [("a", "A"), ("b", "B"), ("c", "C")]
        self.assertEqual(latest_seasons(options, 2), ["b", "c"])


class RastrearActivasTests(TestCase):
    def setUp(self):
        self.source = ResultSource.objects.create(
            name="Victoria Falls", base_url=BASE, permission=Race.Permission.ALLOWED, enabled=True, config=CRAWL)

    def run_command(self, fetcher=None, **options):
        out, err = StringIO(), StringIO()
        with mock.patch.object(fetch, "fetch", side_effect=fetcher or FakeSite()):
            call_command("rastrear_activas", stdout=out, stderr=err, **options)
        return out.getvalue() + err.getvalue()

    def test_simulation_saves_nothing(self):
        text = self.run_command()
        self.assertIn("Victoria Falls: 3 carreras nuevas (simulación, nada guardado)", text)
        self.assertIn("revisar a mano · Pre-Final", text)
        self.assertFalse(ImportJob.objects.exists())

    def test_queue_and_no_duplicates(self):
        self.assertIn("Victoria Falls: 3 carreras nuevas puestas en cola.", self.run_command(encolar=True))
        self.assertEqual(ImportJob.objects.filter(status=ImportJob.Status.QUEUED).count(), 3)
        self.assertIn("Victoria Falls: 0 carreras nuevas", self.run_command(encolar=True))
        self.assertEqual(ImportJob.objects.count(), 3)

    def test_only_recent_seasons_are_read(self):
        site = FakeSite()
        self.run_command(fetcher=site, ultimas=1)
        self.assertTrue(any("seasonId=16" in url for url, _ in site.calls))
        self.assertFalse(any("seasonId=15" in url for url, _ in site.calls))

    def test_inactive_or_forbidden_sources_are_never_touched(self):
        self.source.enabled = False
        self.source.save()
        self.assertIn("No hay fuentes activas", self.run_command(encolar=True))
        self.source.enabled, self.source.permission = True, Race.Permission.NOT_ALLOWED
        self.source.save()
        self.assertIn("No hay fuentes activas", self.run_command(encolar=True))
        self.assertFalse(ImportJob.objects.exists())

    def test_a_failing_source_does_not_stop_the_others(self):
        other = ResultSource.objects.create(
            name="Otra", base_url="https://otra.example", permission=Race.Permission.ALLOWED, enabled=True,
            config={"crawl": {**CRAWL["crawl"], "list_url": "https://otra.example/results.php?opt=1"}})
        site = FakeSite()

        def fetcher(url, base_url, jar=None):
            if base_url == other.base_url:
                raise fetch.Blocked("El robots.txt de la web no permite leer esta página.")
            return site(url, base_url, jar=jar)

        with self.assertRaisesMessage(CommandError, "Otra"):
            self.run_command(fetcher=fetcher, encolar=True)
        self.assertEqual(ImportJob.objects.filter(source=self.source).count(), 3)
