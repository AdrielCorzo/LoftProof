"""Variantes de anilla («el sistema entiende que es la misma paloma») y el comando importar_palomar."""
import json
import tempfile
from datetime import date
from io import StringIO
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from accounts.models import User
from loft import services
from loft.models import LoftBird, Pair, PigeonNote, SeasonBird
from pigeons.lookup import add_alias, find_pigeon, own_match, ring_signature
from pigeons.models import Pigeon, RingAlias
from pigeons.rings import normalize_ring, ring_key
from races.ingest import import_rows
from races.models import Race
from races.parse import Row


class FloridaDerbyRingTests(SimpleTestCase):
    def test_number_before_federation_and_glued_year(self):
        for raw, ring in (("080-AU26-CORZO", "US-26-AU-CORZO-080"), ("18-AU26-CORZO", "US-26-AU-CORZO-18"),
                          ("01-AU26-CORZO", "US-26-AU-CORZO-01")):
            with self.subTest(raw=raw):
                result = normalize_ring(raw)
                self.assertEqual((result.ring, result.ok), (ring, True))
                self.assertEqual(normalize_ring(result.ring).ring, ring)  # estable al repetir

    def test_other_formats_do_not_change(self):
        for raw, ring in (("AU25 HASH 68", "US-25-AU-HASH-68"), ("PHA 25-1310902", "PH-25-PHA-1310902"),
                          ("12-NL-1999319", "NL-12-1999319"), ("AU 2026 CORZO 15", "US-26-AU-CORZO-15")):
            self.assertEqual(normalize_ring(raw).ring, ring)

    def test_signature_reads_year_and_number_in_any_order(self):
        for raw in ("015/26", "015-2026", "AU-2026-CORZ-15", "15-AU26-CORZO", "AU 26 015 Corzo Loft"):
            with self.subTest(raw=raw):
                year, number, _club = ring_signature(raw)
                self.assertEqual((year, number), (2026, 15))
        self.assertEqual(ring_signature("SCH 2328/2023")[:2], (2023, 2328))
        self.assertEqual(ring_signature("2328/23")[:2], (2023, 2328))
        self.assertIsNone(ring_signature("12/15"))  # no se sabe cuál es el año
        self.assertIsNone(ring_signature("3818"))


class RingAliasTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana@example.com", "x" * 12, name="Ana", loft_name="Corzo Loft")
        self.ben = User.objects.create_user("ben@example.com", "x" * 12, name="Ben", loft_name="Otro Loft")
        self.season = services.season_for(self.ana, 2026)
        self.bird = services.add_bird(self.season, "AU 26 015 Corzo Loft", category=SeasonBird.Category.YOUNG)[0].pigeon

    def test_only_complete_variants_are_saved(self):
        self.assertEqual(add_alias(self.bird, "AU-2026-CORZ-15"), "added")
        self.assertEqual(add_alias(self.bird, "AU-2026-CORZ-15"), "exists")
        self.assertEqual(add_alias(self.bird, "015/26"), "short")      # sin federación ni año claro
        self.assertEqual(add_alias(self.bird, "AU 26/015"), "short")   # sin club: puede ser de cualquier club
        self.assertEqual(add_alias(self.bird, "AU 26 015 Corzo Loft"), "same")
        other = Pigeon.objects.create(ring="AU 2026 ARPU 15", owner=self.ben)
        self.assertEqual(add_alias(self.bird, "AU 2026 ARPU 15"), "taken")
        self.assertEqual(add_alias(other, "AU-2026-CORZ-15"), "taken")
        self.assertEqual(find_pigeon("au 2026 corz 15"), self.bird)

    def test_admin_validation_of_variant(self):
        alias = RingAlias(pigeon=self.bird, raw="015/26")
        with self.assertRaises(ValidationError):
            alias.full_clean()
        alias = RingAlias(pigeon=self.bird, raw="15-AU26-CORZO")
        alias.full_clean(exclude=["key"])
        alias.save()
        self.assertEqual(alias.key, "US-26-AU-CORZO-15")

    def test_short_ring_in_own_loft_is_the_same_pigeon(self):
        entry, outcome = services.add_bird(self.season, "015/26")
        self.assertEqual((entry.pigeon, outcome), (self.bird, "mine"))
        entry, outcome = services.add_bird(self.season, "AU-2026-CORZ-15")
        self.assertEqual(entry.pigeon, self.bird)
        # Otro club con el mismo número y año no es la misma paloma.
        self.assertIsNone(own_match(self.ana, "AU 2026 ARPU 15"))
        # En otro palomar, «015/26» no identifica la paloma de Ana.
        self.assertIsNone(own_match(self.ben, "015/26"))

    def test_two_candidates_means_no_guess(self):
        services.add_bird(self.season, "AU 2026 ARPU 15")
        self.assertIsNone(own_match(self.ana, "015/26"))

    def test_results_from_another_source_find_the_pigeon(self):
        add_alias(self.bird, "15-AU26-CORZO")
        race = Race.objects.create(name="Training", date=date(2026, 12, 6), country="US", tier="club", field_size=300,
                                   distance_km=100, permission="allowed", source_status="imported")
        stats, touched = import_rows(race, [Row(rank=1, ring="15-AU26-CORZO", loft="Pino's Loft")])
        self.assertEqual(stats["new_pigeons"], 0)
        self.assertEqual(touched, [self.bird.pk])
        self.assertEqual(self.bird.results.count(), 1)

    def test_pigeon_page_redirects_from_variant(self):
        from django.urls import reverse

        add_alias(self.bird, "AU-2026-CORZ-15")
        response = self.client.get(reverse("web:pigeon", args=[ring_key("AU-2026-CORZ-15")]))
        self.assertIn(response.status_code, (301, 302))
        self.assertIn(self.bird.ring, response["Location"])


def sample_file(tmp: Path) -> Path:
    data = {
        "formato": "loftproof-palomar-1", "region": "us", "fuente": "prueba",
        "temporadas": [{"ano": 2026, "parejas": [{
            "numero": 4,
            "macho": {"anilla": "5746/24", "variantes": ["5746-2024"], "sexo": "M", "color": "empedrado", "linea": "Abel"},
            "hembra": {"anilla": "AU 13822/2024", "variantes": ["13822/24"], "sexo": "H"},
            "pichones": [
                {"anilla": "AU 26 015 Corzo Loft", "variantes": ["015/26", "AU-2026-CORZ-15"], "nacio": "2026-02-15",
                 "situacion": "regalada", "nota_situacion": "Regalada a Frank."},
                {"anilla": "AU 26 033 Corzo Loft", "variantes": ["033/26", "33-AU26-CORZO"], "sexo": "M",
                 "situacion": "perdida", "nota_situacion": "Missing en el FPD."},
                {"anilla": "AU 26 100 Corzo Loft", "variantes": ["100-AU26-CORZO"], "nombre": "Super 100", "sexo": "H"},
            ]}], "otras": []}],
        "para_corregir": [{"que": "no se importa"}],
        "por_confirmar": {"posiblemente_tuyas": [{"anilla": "AU 2020 APCO 895"}]},
    }
    path = tmp / "palomar.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class ImportCommandTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("corzo@example.com", "x" * 12, name="Adriel", loft_name="Corzo Loft")
        self.tmp = Path(tempfile.mkdtemp())
        self.path = sample_file(self.tmp)

    def run_cmd(self, *extra):
        out = StringIO()
        call_command("importar_palomar", "--email", "CORZO@example.com", "--archivo", str(self.path), *extra, stdout=out)
        return out.getvalue()

    def test_dry_run_saves_nothing(self):
        output = self.run_cmd()
        self.assertIn("SIMULACIÓN", output)
        self.assertIn("Parejas: 1 · pichones: 3", output)
        self.assertFalse(Pigeon.objects.exists())
        self.assertFalse(Pair.objects.exists())

    def test_apply_imports_unverified_with_variants_and_situations(self):
        output = self.run_cmd("--aplicar")
        self.assertIn("GUARDADO", output)
        pair = Pair.objects.get(season__user=self.user, season__year=2026, number=4)
        self.assertEqual(pair.region.code, "us")
        kids = Pigeon.objects.filter(sire=pair.sire, dam=pair.dam)
        self.assertEqual(kids.count(), 3)
        self.assertFalse(kids.exclude(link_status=Pigeon.LinkStatus.PENDING).exists())  # todo sin verificar
        bird = find_pigeon("AU-2026-CORZ-15")
        self.assertEqual(bird.ring_display, "AU 26 015 Corzo Loft")
        self.assertEqual(find_pigeon("33-AU26-CORZO").ring_display, "AU 26 033 Corzo Loft")
        self.assertEqual(find_pigeon("100-AU26-CORZO").name, "Super 100")
        self.assertEqual(LoftBird.objects.get(user=self.user, pigeon=bird).status, LoftBird.Status.GIFTED)
        lost = find_pigeon("33-AU26-CORZO")
        self.assertEqual(LoftBird.objects.get(user=self.user, pigeon=lost).status, LoftBird.Status.LOST)
        note = PigeonNote.objects.get(user=self.user, pigeon=bird, category=PigeonNote.Category.OTHER)
        self.assertIn("Nació: 2026-02-15", note.body)
        self.assertIn("015/26", note.body)
        self.assertFalse(Pigeon.objects.filter(ring=ring_key("AU 2020 APCO 895")).exists())  # por confirmar: no entra

    def test_repeating_does_not_duplicate(self):
        self.run_cmd("--aplicar")
        counts = (Pigeon.objects.count(), RingAlias.objects.count(), PigeonNote.objects.count(), Pair.objects.count())
        output = self.run_cmd("--aplicar")
        self.assertEqual(counts, (Pigeon.objects.count(), RingAlias.objects.count(), PigeonNote.objects.count(),
                                  Pair.objects.count()))
        self.assertIn("Palomas nuevas: 0", output)

    def test_other_accounts_pigeon_is_reported_not_taken(self):
        ben = User.objects.create_user("ben@example.com", "x" * 12, name="Ben", loft_name="Otro")
        theirs = Pigeon.objects.create(ring="AU 13822/2024", owner=ben, sex="H")
        output = self.run_cmd("--aplicar")
        self.assertIn("es de otra cuenta", output)
        theirs.refresh_from_db()
        self.assertEqual(theirs.owner, ben)
        self.assertFalse(theirs.ring_aliases.exists())

    def test_errors(self):
        with self.assertRaises(CommandError):
            call_command("importar_palomar", "--email", "nadie@example.com", "--archivo", str(self.path), stdout=StringIO())
        bad = self.tmp / "malo.json"
        bad.write_text('{"formato": "otro"}', encoding="utf-8")
        with self.assertRaises(CommandError):
            call_command("importar_palomar", "--email", "corzo@example.com", "--archivo", str(bad), stdout=StringIO())
