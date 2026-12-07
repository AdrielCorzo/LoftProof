import json
from pathlib import Path

from django.test import SimpleTestCase

from pigeons.rings import normalize_ring, ring_country_year

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "prototype_parity.json").read_text(encoding="utf-8"))


class RingNormalizationTests(SimpleTestCase):
    def test_matches_prototype_for_every_sample(self):
        for raw, expected in FIXTURE["rings"].items():
            with self.subTest(raw=raw):
                result = normalize_ring(raw)
                self.assertEqual(result.ring, expected["ring"])
                self.assertEqual(result.ok, expected["ok"])

    def test_printed_pedigree_formats(self):
        self.assertEqual(normalize_ring("12-NL-1999319").ring, "NL-12-1999319")
        self.assertEqual(normalize_ring("11-BELG-6219399").ring, "BE-11-6219399")
        self.assertEqual(normalize_ring("BE256100101").ring, "BE-25-6100101")
        self.assertEqual(normalize_ring("be 2025 6100101").ring, "BE-25-6100101")

    def test_normalized_rings_are_stable(self):
        for bird in FIXTURE["seed"]["birds"]:
            with self.subTest(ring=bird["id"]):
                self.assertEqual(normalize_ring(bird["id"]).ring, bird["id"])

    def test_international_derby_rings(self):
        for raw, ring in (("QATAR HPHC 25-96", "QA-25-HPHC-96"), ("KW CLUB 25-21032", "KW-25-CLUB-21032"),
                          ("IRAQ UNION 22-9000179", "IQ-22-UNION-9000179"), ("TR25 16-03158", "TR-25-16-03158"),
                          ("ZW25 VFWC 0540", "ZW-25-VFWC-0540"), ("UAE 25-1234", "AE-25-1234"),
                          ("EG25-453", "EG-25-453"), ("ARG24-1746912", "AR-24-1746912"),
                          ("THAI 25-123456", "TH-25-123456"), ("KSA 25 99", "KSA-25-99"),
                          ("AUS 25 1234", "AUS-25-1234"), ("AU25 HASH 68", "US-25-AU-HASH-68"),
                          ("SA 25 12345", "ZA-25-12345"), ("AUSTRIA 503-25-690", "AT-25-503-690"),
                          ("BULGARIA 25-60567", "BG-25-60567"), ("SLOVENIJA 107-25-6915", "SI-25-107-6915"),
                          ("MAROC 25-21567", "MA-25-21567"), ("MOZ ACMA 25-712", "MZ-25-ACMA-712"),
                          ("PHA 25-1310902", "PH-25-PHA-1310902"), ("AUSTRALIA 25 123", "AUS-25-123")):
            with self.subTest(raw=raw):
                result = normalize_ring(raw)
                self.assertEqual((result.ring, result.ok), (ring, True))
                self.assertEqual(normalize_ring(result.ring).ring, ring)  # estable al repetir

    def test_codes_without_year_are_not_rings(self):
        for raw in ("KW020", "KSA007", "ZA017", "RUZELL BALDAGO BINANGONAN RIZAL 25-679"):
            with self.subTest(raw=raw):
                self.assertFalse(normalize_ring(raw).ok)

    def test_provisional_derby_codes(self):
        from pigeons.rings import is_placeholder

        for raw in ("KW020", "ZA017", "KSA 023", "PHIL006", "HUNG016", "QT027"):
            self.assertTrue(is_placeholder(raw), raw)
        for raw in ("KT 25-09978", "RUZELL BALDAGO BINANGONAN RIZAL 25-679", "BE-25-6100101", "BBCM 2K SDR 25-2520180"):
            self.assertFalse(is_placeholder(raw), raw)

    def test_every_country_code_maps_to_itself(self):
        from pigeons.rings import COUNTRY_ALIASES

        self.assertEqual({v for v in COUNTRY_ALIASES.values() if COUNTRY_ALIASES.get(v) != v}, set())

    def test_unreadable_ring_is_flagged(self):
        result = normalize_ring("sin anilla")
        self.assertFalse(result.ok)
        self.assertEqual(result.ring, "SIN-ANILLA")
        self.assertEqual(normalize_ring("").ring, "")

    def test_country_and_year(self):
        self.assertEqual(ring_country_year("BE-25-6100101"), ("BE", 2025))
        self.assertEqual(ring_country_year("BE-94-6661024"), ("BE", 1994))
        self.assertIsNone(ring_country_year("12345"))
        # El país de la paloma tiene 2 letras aunque la anilla lleve un prefijo de 3.
        self.assertEqual(ring_country_year("KSA-25-99"), ("SA", 2025))
        self.assertEqual(ring_country_year("AUS-25-1234"), ("AU", 2025))
