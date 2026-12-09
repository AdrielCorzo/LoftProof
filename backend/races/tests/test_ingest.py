from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from ledger.models import LedgerEntry
from loft import services
from pigeons.models import Pigeon
from races import fetch
from races.ingest import run_job, run_queue
from races.models import ImportJob, Race, Result, ResultSource
from races.parse import parse

DERBY_HTML = """<html><body>
<table><tr><td>Menú</td><td>Inicio</td></tr></table>
<table>
  <tr><th>Pos.</th><th>Owner</th><th>Country</th><th>Ring No.</th><th>Pigeon name</th><th>Speed</th></tr>
  <tr><td>1</td><td>Van Roy Duiven</td><td>BE</td><td>BE 2025 6100101</td><td>Storm Jr</td><td>1520,3</td></tr>
  <tr><td>2</td><td>Loft Sanabria</td><td>CU</td><td>CU-25-0412</td><td>Rayo</td><td>1511,0</td></tr>
  <tr><td>3</td><td>De Vos</td><td>NL</td><td>NL-25-1234567</td><td></td><td>1499,9</td></tr>
  <tr><td>4</td><td>De Vos</td><td>NL</td><td>NOT-A-RING</td><td></td><td>1450,0</td></tr>
</table></body></html>"""

NO_HEADER_CSV = "1;Juan;BE-25-6100101\n2;Pedro;NL-25-1234567\n3;Ana;CU-25-0412\n"


class ParseTests(TestCase):
    def test_html_table_with_headers(self):
        rows = parse(DERBY_HTML, "html_table")
        self.assertEqual(len(rows), 4)
        self.assertEqual((rows[0].rank, rows[0].ring, rows[0].loft, rows[0].name),
                         (1, "BE 2025 6100101", "Van Roy Duiven", "Storm Jr"))

    def test_csv_without_headers_detects_ring_column(self):
        rows = parse(NO_HEADER_CSV, "csv")
        self.assertEqual([(r.rank, r.ring) for r in rows], [(1, "BE-25-6100101"), (2, "NL-25-1234567"), (3, "CU-25-0412")])

    def test_manual_columns(self):
        rows = parse(DERBY_HTML, "html_table", {"table": 1, "columns": {"rank": 0, "ring": 3, "loft": 1}})
        self.assertEqual(rows[1].loft, "Loft Sanabria")


class FetchSafetyTests(TestCase):
    def test_only_same_site_and_public_addresses(self):
        self.assertTrue(fetch.same_site("https://results.example.com/a", "https://example.com"))
        self.assertFalse(fetch.same_site("https://evil.com/a", "https://example.com"))
        with self.assertRaises(fetch.Blocked):
            fetch.fetch("https://evil.com/a", "https://example.com")
        with self.assertRaises(fetch.Blocked):
            fetch.fetch("file:///etc/passwd", "https://example.com")
        with self.assertRaises(fetch.Blocked):
            fetch.check_public("127.0.0.1")

    def test_robots_txt_is_respected(self):
        with mock.patch("races.fetch._get", return_value="User-agent: *\nDisallow: /results/\n"):
            self.assertFalse(fetch.robots_allows("https://example.com/results/2026.html", "https://example.com"))
            self.assertTrue(fetch.robots_allows("https://example.com/news.html", "https://example.com"))
        with mock.patch("races.fetch._get", side_effect=fetch.FetchError("La web respondió 404.")):
            self.assertTrue(fetch.robots_allows("https://example.com/r.html", "https://example.com"))


class IngestTests(TestCase):
    def setUp(self):
        self.source = ResultSource.objects.create(name="Derby Ejemplo", base_url="https://derby.example.com",
                                                  permission=Race.Permission.ALLOWED, enabled=True)
        self.user = get_user_model().objects.create_user("ana@example.com", "x" * 12, name="Ana",
                                                         loft_name="Loft Sanabria")
        # Una paloma ya registrada con padres: su familia debe recalcularse.
        season = services.season_for(self.user, 2025)
        pair, _ = services.add_pair(season, 1, "CU-21-0001", "CU-21-0002")
        services.add_youngster(pair, "CU-25-0412")

    def job(self, **extra):
        data = {"source": self.source, "url": "https://derby.example.com/final-2025.html", "race_name": "Final 2025",
                "race_date": date(2025, 11, 22), "tier": Race.Tier.FINAL, "country": "pr", "field_size": 1800}
        data.update(extra)
        return ImportJob.objects.create(**data)

    def test_import_creates_unclaimed_pigeons_and_results(self):
        job = run_job(self.job(), fetcher=lambda url, base: DERBY_HTML)
        self.assertEqual(job.status, ImportJob.Status.DONE, job.error)
        self.assertEqual((job.stats["results"], job.stats["new_pigeons"], job.stats["hidden"], job.stats["bad_rings"]),
                         (3, 2, 1, 0))
        race = Race.objects.get()
        self.assertEqual((race.country, race.field_size, race.source, race.permission), ("PR", 1800, self.source, "allowed"))
        storm = Pigeon.objects.get(ring="BE-25-6100101")
        self.assertEqual((storm.owner, storm.owner_label, storm.name), (None, "Van Roy Duiven", "Storm Jr"))
        rayo = Pigeon.objects.get(ring="CU-25-0412")
        self.assertEqual(rayo.owner, self.user)  # ya era de una cuenta: no cambia
        self.assertEqual(Result.objects.get(pigeon=rayo).rank, 2)
        sire = Pigeon.objects.get(ring="CU-21-0001")
        self.assertGreater(sire.score, 50)  # el resultado del hijo sube la puntuación del padre
        self.assertTrue(LedgerEntry.objects.filter(action="race.import").exists())
        # Reimportar la misma página no duplica nada.
        run_job(self.job(), fetcher=lambda url, base: DERBY_HTML)
        self.assertEqual(Race.objects.count(), 1)
        self.assertEqual(Result.objects.count(), 3)

    def test_rings_are_kept_as_they_appear_and_custom_rings_are_imported(self):
        from races.ingest import import_rows
        from races.parse import Row

        race = Race.objects.create(name="Carrera", date=date(2026, 5, 2), country="ZW", field_size=10)
        rows = [Row(1, "UNPAID"), Row(2, "-"), Row(3, "Loft Ana 7/25"), Row(4, "loft ana 7-25"), Row(5, "QATAR HPHC 25-96"),
                Row(6, "RUZELL BALDAGO BINANGONAN RIZAL 25-679"), Row(7, "X" * 61 + "1")]
        stats, touched = import_rows(race, rows)
        self.assertEqual((stats["hidden"], stats["custom"], stats["duplicates"], stats["bad_rings"], stats["results"]),
                         (2, 3, 1, 1, 3))
        self.assertEqual(stats["custom_examples"], ["Loft Ana 7/25", "loft ana 7-25", "RUZELL BALDAGO BINANGONAN RIZAL 25-679"])
        shown = [Pigeon.objects.get(pk=pk).ring_display for pk in touched]
        self.assertEqual(shown, ["Loft Ana 7/25", "QATAR HPHC 25-96", "RUZELL BALDAGO BINANGONAN RIZAL 25-679"])
        qatar = Pigeon.objects.get(ring="QA-25-HPHC-96")  # clave interna para no duplicar
        self.assertEqual((qatar.country, qatar.year), ("QA", 2025))
        custom = Pigeon.objects.get(ring="LOFT-ANA-7-25")
        self.assertEqual((custom.country, custom.year), ("", None))  # una anilla personalizada no dice año

    def test_provisional_codes_are_not_rings(self):
        from races.ingest import import_rows
        from races.parse import Row

        race = Race.objects.create(name="Carrera", date=date(2026, 5, 2), country="ZW", field_size=10)
        rows = [Row(1, "KW020"), Row(2, "KSA 023"), Row(3, "PHIL006"), Row(4, "RUZELL BALDAGO PHILLIPINES 26-499"),
                Row(5, "KT 25-09978")]
        stats, touched = import_rows(race, rows)
        self.assertEqual((stats["hidden"], stats["custom"], stats["results"]), (3, 2, 2))
        self.assertFalse(Pigeon.objects.filter(ring__in=["KW-020", "KSA-023", "PHIL-006"]).exists())

    def test_reimport_drops_results_that_are_no_longer_published(self):
        page = """<table><tr><th>Pos</th><th>Fancier</th><th>Ring</th></tr>
        <tr><td>1</td><td>A</td><td>BE-25-6100101</td></tr><tr><td>2</td><td>B</td><td>KW020</td></tr>
        <tr><td>3</td><td>C</td><td>QA 25 777</td></tr></table>"""
        job = run_job(self.job(), fetcher=lambda u, b: page)
        race = job.race
        # Lo que se importó con la versión anterior (códigos provisionales como palomas).
        old = Pigeon.objects.create(ring="KW020")
        kept = Pigeon.objects.create(ring="KW021")
        services.add_bird(services.season_for(self.user, 2026), "KW021")  # está en el palomar de alguien
        Result.objects.create(race=race, pigeon=old, rank=2)
        Result.objects.create(race=race, pigeon=kept, rank=4)
        again = self.job()
        again.force = True  # la carrera ya pasó sus 5 días: la reimportación la pide el administrador
        again.save(update_fields=["force"])
        job = run_job(again, fetcher=lambda u, b: page)
        self.assertEqual((job.stats["removed_results"], job.stats["removed_pigeons"]), (2, 1))
        self.assertEqual(set(Result.objects.filter(race=race).values_list("pigeon__ring", flat=True)),
                         {"BE-25-6100101", "QA-25-777"})
        self.assertFalse(Pigeon.objects.filter(pk=old.pk).exists())
        self.assertTrue(Pigeon.objects.filter(pk=kept.pk).exists())  # la usa un palomar: no se borra

    def test_reimport_fills_in_the_ring_as_it_appears(self):
        from races.ingest import import_rows
        from races.parse import Row

        old = Pigeon.objects.create(ring="BE-25-6100101")
        self.assertEqual(old.ring_display, "BE-25-6100101")
        race = Race.objects.create(name="Carrera", date=date(2026, 5, 2), country="ZW", field_size=10)
        import_rows(race, [Row(1, "BE 25-6100101")])
        old.refresh_from_db()
        self.assertEqual((old.ring, old.ring_display), ("BE-25-6100101", "BE 25-6100101"))

    def test_three_letter_ring_prefixes_save_a_two_letter_country(self):
        from races.ingest import import_rows
        from races.parse import Row

        race = Race.objects.create(name="Carrera", date=date(2026, 5, 2), country="ZW", field_size=10)
        stats, _touched = import_rows(race, [Row(1, "KSA 25 99"), Row(2, "AUS 25 1234")])
        self.assertEqual(stats["results"], 2)
        self.assertEqual(sorted(Pigeon.objects.filter(ring__in=["KSA-25-99", "AUS-25-1234"])
                                .values_list("country", flat=True)), ["AU", "SA"])

    def test_unclaimed_pigeon_can_be_claimed_later(self):
        run_job(self.job(), fetcher=lambda url, base: DERBY_HTML)
        vanroy = get_user_model().objects.create_user("vr@example.com", "x" * 12, name="Jan", loft_name="Van Roy Duiven")
        _e, outcome = services.add_bird(services.season_for(vanroy, 2025), "BE-25-6100101")
        self.assertEqual(outcome, "claimed")

    def test_blocked_sources(self):
        self.source.enabled = False
        self.source.save()
        self.assertEqual(run_job(self.job(), fetcher=lambda u, b: DERBY_HTML).status, ImportJob.Status.BLOCKED)
        self.source.enabled, self.source.permission = True, Race.Permission.NOT_ALLOWED
        self.source.save()
        self.assertEqual(run_job(self.job(), fetcher=lambda u, b: DERBY_HTML).status, ImportJob.Status.BLOCKED)
        self.source.permission = Race.Permission.ALLOWED
        self.source.save()

        def robots_says_no(url, base):
            raise fetch.Blocked("El robots.txt de la web no permite leer esta página.")

        job = run_job(self.job(), fetcher=robots_says_no)
        self.assertEqual(job.status, ImportJob.Status.BLOCKED)
        self.source.refresh_from_db()
        self.assertFalse(self.source.robots_allowed)
        self.assertFalse(Race.objects.exists())

    def test_queue_survives_errors(self):
        self.job()
        self.job(url="https://derby.example.com/otra.html")

        calls = []

        def fetcher(url, base):
            calls.append(url)
            if "otra" in url:
                raise RuntimeError("se cayó")
            return DERBY_HTML

        jobs = run_queue(5, fetcher=fetcher)
        self.assertEqual(sorted(j.status for j in jobs), ["done", "failed"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(run_queue(5, fetcher=fetcher), [])

    @override_settings(SCRAPER_MAX_MB=5)
    def test_empty_page_fails_clearly(self):
        job = run_job(self.job(), fetcher=lambda u, b: "<html><p>Sin tabla</p></html>")
        self.assertEqual(job.status, ImportJob.Status.FAILED)
        self.assertIn("tabla", job.error)
