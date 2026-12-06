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

    def test_unreadable_ring_is_flagged(self):
        result = normalize_ring("sin anilla")
        self.assertFalse(result.ok)
        self.assertEqual(result.ring, "SIN-ANILLA")
        self.assertEqual(normalize_ring("").ring, "")

    def test_country_and_year(self):
        self.assertEqual(ring_country_year("BE-25-6100101"), ("BE", 2025))
        self.assertEqual(ring_country_year("BE-94-6661024"), ("BE", 1994))
        self.assertIsNone(ring_country_year("12345"))
