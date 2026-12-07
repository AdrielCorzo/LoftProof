import json
from datetime import date
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import TestCase

from pigeons.models import Pigeon
from pigeons.scoring import WEIGHTS, Params, compute_score, family, performance, update_score
from races.models import Race, Result

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "prototype_parity.json").read_text(encoding="utf-8"))
TODAY = date(2026, 12, 6)  # fecha fija del prototipo

TIER = {"final": "final", "nacional": "national", "hotspot": "hotspot", "club": "club"}
PERM = {"ok": "allowed", "deal": "agreement", "manual": "organizer", "no": "not_allowed"}
SRC = {"imp": "imported", "rev": "review", "q": "queued", "ex": "excluded"}
STATUS = {"v": "verified", "p": "pending", "d": "disputed", "r": "rejected"}


def load_prototype_seed():
    seed = FIXTURE["seed"]
    races = {}
    for r in seed["races"]:
        name = r["n"]["es"] if isinstance(r["n"], dict) else r["n"]
        races[r["id"]] = Race.objects.create(
            name=name, date=r["d"], country=r["p"], tier=TIER[r["t"]], field_size=r["f"],
            permission=PERM[r["perm"]], source_status=SRC[r["src"]],
        )
    birds = {}
    for b in seed["birds"]:
        birds[b["id"]] = Pigeon.objects.create(
            ring=b["id"], name=b["n"], owner_label=b["o"], sex=b["s"], year=b["y"], link_status=STATUS[b["st"]]
        )
    for b in seed["birds"]:
        pigeon = birds[b["id"]]
        pigeon.sire = birds.get(b["si"])
        pigeon.dam = birds.get(b["da"])
        pigeon.save(update_fields=["sire", "dam"])
    for q in seed["results"]:
        Result.objects.create(race=races[q["r"]], pigeon=birds[q["b"]], rank=q["rk"] or None)
    return birds


class ScoreParityTests(TestCase):
    """La puntuación del backend tiene que dar lo mismo que el prototipo con los mismos datos."""

    @classmethod
    def setUpTestData(cls):
        cls.birds = load_prototype_seed()

    def test_every_pigeon_matches_prototype(self):
        from dataclasses import replace

        # El prototipo no contaba a los sobrinos y el lote tenía tope 1 (1.000 palomas): con eso es idéntico.
        prototype = replace(Params.defaults(), weights={**WEIGHTS, "nephew": 0.0}, field_cap=1.0)
        for ring, expected in FIXTURE["scores"].items():
            with self.subTest(ring=ring):
                result = compute_score(self.birds[ring], today=TODAY, params=prototype)
                self.assertAlmostEqual(result.score, expected["s"], delta=0.05)
                self.assertAlmostEqual(result.confidence, expected["c"], delta=0.002)
                self.assertEqual(result.results_used, expected["n"])
                self.assertEqual(result.relatives_with_results, expected["k"])

    def test_nephews_count_by_default(self):
        from dataclasses import replace

        without = replace(Params.defaults(), weights={**WEIGHTS, "nephew": 0.0})
        differs = [ring for ring in FIXTURE["scores"]
                   if abs(compute_score(self.birds[ring], today=TODAY, params=without).score
                          - compute_score(self.birds[ring], today=TODAY, params=Params.defaults()).score) > 0.01]
        self.assertTrue(differs)  # quien tiene sobrinos con resultados cambia de puntuación
        self.assertIn("nephew", family(self.birds[differs[0]]).values())

    def test_update_score_saves_value(self):
        pigeon = self.birds["BE-25-6100101"]
        result = update_score(pigeon, today=TODAY)
        pigeon.refresh_from_db()
        self.assertAlmostEqual(pigeon.score, result.score, places=2)
        self.assertIsNotNone(pigeon.score_updated_at)

    def test_family_relations(self):
        rel = family(self.birds["BE-25-6100101"])
        self.assertEqual(rel[self.birds["BE-21-6040011"].pk], "parent")
        self.assertNotIn(self.birds["BE-25-6100101"].pk, rel)


class PerformanceTests(TestCase):
    def test_curve(self):
        self.assertEqual(performance(1, 2000), 100)
        self.assertEqual(performance(None, 2000), 15)
        self.assertAlmostEqual(performance(1000, 1999), 51.25, places=2)

    def test_lone_pigeon_is_neutral(self):
        pigeon = Pigeon.objects.create(ring="BE-24-1234567")
        result = compute_score(pigeon, today=TODAY)
        self.assertEqual(result.score, 50)
        self.assertEqual(result.confidence, 0)


class PigeonModelTests(TestCase):
    def test_ring_is_normalized_and_raw_kept(self):
        pigeon = Pigeon.objects.create(ring="12-NL-1999319", name="Vos Marietje")
        self.assertEqual(pigeon.ring, "NL-12-1999319")
        self.assertEqual(pigeon.ring_raw, "12-NL-1999319")
        self.assertEqual(pigeon.country, "NL")
        self.assertEqual(pigeon.year, 2012)

    def test_parent_rules(self):
        hen = Pigeon.objects.create(ring="BE-20-1000001", sex="H", year=2020)
        cock = Pigeon.objects.create(ring="BE-20-1000002", sex="M", year=2020)
        young = Pigeon(ring="BE-19-1000003", year=2019, sire=hen, dam=cock)
        with self.assertRaises(ValidationError) as ctx:
            young.full_clean()
        self.assertIn("sire", ctx.exception.message_dict)
        self.assertIn("dam", ctx.exception.message_dict)
        ok = Pigeon(ring="BE-24-1000004", year=2024, sire=cock, dam=hen)
        ok.full_clean()
