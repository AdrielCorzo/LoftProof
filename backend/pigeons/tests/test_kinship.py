"""Consanguinidad de una pareja: valores de libro, reparto entre antepasados comunes y datos raros."""
import random

from django.test import TestCase, override_settings

from pigeons import kinship
from pigeons.models import Pigeon

VERIFIED = Pigeon.LinkStatus.VERIFIED


class Loft:
    """Crea palomas por nombre: bird("hijo", "padre", "madre")."""

    def __init__(self):
        self.birds = {}

    def bird(self, name, sire=None, dam=None, status=VERIFIED):
        pigeon = Pigeon.objects.create(ring=f"XX-20-{len(self.birds) + 1:06d}", name=name, link_status=status,
                                       sire=self.birds.get(sire), dam=self.birds.get(dam))
        self.birds[name] = pigeon
        return pigeon

    def founders(self, *names):
        for name in names:
            self.bird(name)

    def analyze(self, sire, dam, **kwargs):
        return kinship.analyze(self.birds[sire].pk, self.birds[dam].pk, **kwargs)

    def name_of(self, pigeon_id):
        return next(name for name, pigeon in self.birds.items() if pigeon.pk == pigeon_id)


class TextbookTests(TestCase):
    def setUp(self):
        self.loft = Loft()

    def test_unrelated_birds(self):
        self.loft.founders("a", "b", "c", "d")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "c", "d")
        mating = self.loft.analyze("macho", "hembra")
        self.assertEqual(mating.coi, 0.0)
        self.assertEqual(mating.band, kinship.LOW)
        self.assertEqual(mating.common, [])

    def test_full_siblings(self):
        self.loft.founders("a", "b")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "a", "b")
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.25)
        self.assertEqual(mating.band, kinship.VERY_HIGH)
        self.assertAlmostEqual(mating.relationship, 0.5)
        self.assertEqual({self.loft.name_of(c.pigeon_id): round(c.share, 4) for c in mating.common},
                         {"a": 0.5, "b": 0.5})
        self.assertEqual([(c.sire_generation, c.dam_generation) for c in mating.common], [(2, 2), (2, 2)])

    def test_half_siblings(self):
        self.loft.founders("a", "b", "c")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "a", "c")
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.125)
        self.assertEqual(mating.band, kinship.HIGH)

    def test_father_and_daughter(self):
        self.loft.founders("macho", "b")
        self.loft.bird("hembra", "macho", "b")
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.25)
        only = mating.common[0]
        self.assertEqual(self.loft.name_of(only.pigeon_id), "macho")
        self.assertEqual((only.sire_generation, only.dam_generation), (1, 2))  # el antepasado común es el propio macho
        self.assertAlmostEqual(only.share, 1.0)

    def test_grandfather_and_granddaughter(self):
        self.loft.founders("macho", "b", "c")
        self.loft.bird("hija", "macho", "b")
        self.loft.bird("hembra", "c", "hija")
        self.assertAlmostEqual(self.loft.analyze("macho", "hembra").coi, 0.125)

    def test_first_cousins(self):
        self.loft.founders("a", "b", "c", "d")
        self.loft.bird("p1", "a", "b")
        self.loft.bird("p2", "a", "b")
        self.loft.bird("macho", "p1", "c")
        self.loft.bird("hembra", "d", "p2")
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.0625)
        self.assertEqual(mating.band, kinship.MODERATE)
        self.assertEqual({(c.sire_generation, c.dam_generation) for c in mating.common}, {(3, 3)})

    def test_inbred_common_ancestor_counts_more(self):
        # El padre común de dos medios hermanos es hijo de hermanos completos (F = 0,25): 0,125 × 1,25.
        self.loft.founders("a", "b", "x", "y")
        self.loft.bird("h1", "a", "b")
        self.loft.bird("h2", "a", "b")
        self.loft.bird("comun", "h1", "h2")
        self.loft.bird("macho", "comun", "x")
        self.loft.bird("hembra", "comun", "y")
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.15625)
        self.assertEqual(len(mating.common), 1)  # a y b solo llegan a través de «comun»: no se cuentan dos veces
        self.assertAlmostEqual(mating.common[0].inbreeding, 0.25)

    def test_parents_own_inbreeding_is_reported(self):
        self.loft.founders("a", "b", "c")
        self.loft.bird("h1", "a", "b")
        self.loft.bird("h2", "a", "b")
        self.loft.bird("macho", "h1", "h2")
        self.loft.bird("hembra", "c")
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.sire_inbreeding, 0.25)
        self.assertEqual(mating.dam_inbreeding, 0.0)
        self.assertEqual(mating.coi, 0.0)

    def test_nested_common_ancestors_split_the_total(self):
        # Hermanos completos cuyos padres son medios hermanos entre sí: comparten padres y un abuelo.
        self.loft.founders("g", "x", "y")
        self.loft.bird("p", "g", "x")
        self.loft.bird("m", "g", "y")
        self.loft.bird("macho", "p", "m")
        self.loft.bird("hembra", "p", "m")
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.3125)
        shares = {self.loft.name_of(c.pigeon_id): c.contribution for c in mating.common}
        self.assertAlmostEqual(shares["p"], 0.125)
        self.assertAlmostEqual(shares["m"], 0.125)
        # Del abuelo solo cuentan los dos pares de caminos que no pasan a la vez por p o por m: 2 · (½)^5.
        self.assertAlmostEqual(shares["g"], 0.0625)
        self.assertAlmostEqual(sum(shares.values()), mating.coi)


class DataTests(TestCase):
    def setUp(self):
        self.loft = Loft()

    def test_rejected_link_does_not_count(self):
        self.loft.founders("a", "b", "c")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "a", "c", status=Pigeon.LinkStatus.REJECTED)
        mating = self.loft.analyze("macho", "hembra")
        self.assertEqual(mating.coi, 0.0)
        self.assertEqual(mating.rejected_links, 1)

    def test_verified_only_figure(self):
        self.loft.founders("a", "b", "c")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "a", "c", status=Pigeon.LinkStatus.PENDING)
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.125)
        self.assertEqual(mating.coi_verified, 0.0)
        self.assertEqual(mating.pending_links, 1)

    def test_disputed_link_counts_and_is_reported(self):
        self.loft.founders("a", "b", "c")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "a", "c", status=Pigeon.LinkStatus.DISPUTED)
        mating = self.loft.analyze("macho", "hembra")
        self.assertAlmostEqual(mating.coi, 0.125)
        self.assertEqual(mating.disputed_links, 1)

    def test_a_loop_in_the_data_is_cut(self):
        self.loft.founders("a", "b")
        macho = self.loft.bird("macho", "a", "b")
        hembra = self.loft.bird("hembra", "a", "b")
        Pigeon.objects.filter(pk=self.loft.birds["a"].pk).update(sire=macho)  # imposible: su propio hijo es su padre
        mating = kinship.analyze(macho.pk, hembra.pk)
        self.assertGreaterEqual(mating.loops, 1)
        self.assertGreater(mating.coi, 0)
        self.assertLessEqual(mating.coi, 1)

    def test_generation_limit(self):
        self.loft.founders("lejano", "x1", "x2", "y1", "y2")
        self.loft.bird("s2", "lejano", "x1")
        self.loft.bird("s1", "s2", "x2")
        self.loft.bird("macho", "s1")
        self.loft.bird("d2", "lejano", "y1")
        self.loft.bird("d1", "d2", "y2")
        self.loft.bird("hembra", None, "d1")
        self.assertAlmostEqual(self.loft.analyze("macho", "hembra", generations=3).coi, 0.5 ** 7)
        self.assertEqual(self.loft.analyze("macho", "hembra", generations=2).coi, 0.0)  # «lejano» queda fuera

    def test_completeness_by_generation(self):
        self.loft.founders("a", "b", "c")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "c")
        mating = self.loft.analyze("macho", "hembra", generations=3)
        self.assertEqual(mating.completeness[:3], [1.0, 0.75, 0.0])
        self.assertEqual(mating.reliability, "low")
        self.assertAlmostEqual(mating.equivalent_generations, 1.75)

    def test_complete_pedigree_is_reliable(self):
        def build(name, depth):
            if depth == 0:
                return self.loft.bird(name)
            build(name + "s", depth - 1)
            build(name + "d", depth - 1)
            return self.loft.bird(name, name + "s", name + "d")

        build("m", 3)
        build("h", 3)
        mating = self.loft.analyze("m", "h")
        self.assertEqual(mating.completeness[:4], [1.0, 1.0, 1.0, 1.0])
        self.assertEqual(mating.reliability, "high")
        self.assertEqual(mating.ancestors, 28)

    def test_one_query_per_generation(self):
        self.loft.founders("a", "b")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "a", "b")
        with self.assertNumQueries(2):  # los dos padres y sus padres; por encima ya no hay nadie
            self.loft.analyze("macho", "hembra")

    @override_settings(PAIRING_MAX_ANCESTORS=3)
    def test_too_many_ancestors_is_flagged(self):
        self.loft.founders("a", "b", "c", "d")
        self.loft.bird("macho", "a", "b")
        self.loft.bird("hembra", "c", "d")
        self.assertTrue(self.loft.analyze("macho", "hembra").truncated)

    def test_budget_stops_a_huge_calculation(self):
        self.loft.founders("a", "b")
        macho = self.loft.bird("macho", "a", "b")
        hembra = self.loft.bird("hembra", "a", "b")
        ancestry = kinship.load_ancestry([macho.pk, hembra.pk])
        with self.assertRaises(kinship.TooComplex):
            kinship.Kinship(ancestry.parents, ancestry.rank, budget=1).between(macho.pk, hembra.pk)

    def test_coi_with_each_candidate(self):
        self.loft.founders("a", "b", "c", "d")
        macho = self.loft.bird("macho", "a", "b")
        hermana = self.loft.bird("hermana", "a", "b")
        media = self.loft.bird("media", "a", "c")
        ajena = self.loft.bird("ajena", "c", "d")
        values = kinship.coi_with_each(macho.pk, [hermana.pk, media.pk, ajena.pk, macho.pk])
        self.assertEqual({pid: round(value, 4) for pid, value in values.items()},
                         {hermana.pk: 0.25, media.pk: 0.125, ajena.pk: 0.0})


class RandomPedigreeTests(TestCase):
    """El reparto por antepasado tiene que sumar siempre el coeficiente, también en pedigríes enrevesados."""

    def test_contributions_always_add_up(self):
        rng = random.Random(2026)
        for _round in range(25):
            parents, rank = {}, {}
            population = list(range(1, 31))
            for pid in population:
                rank[pid] = pid
                older = population[:pid - 1]
                if len(older) >= 2 and rng.random() < 0.8:
                    parents[pid] = tuple(rng.sample(older, 2))
            sire, dam = 29, 30
            calc = kinship.Kinship(parents, rank)
            coi = calc.between(sire, dam)
            common = kinship.common_ancestors(parents, rank, calc, sire, dam)
            self.assertAlmostEqual(sum(c.contribution for c in common), coi, places=10)
            self.assertTrue(all(c.contribution > 0 for c in common))
            self.assertTrue(0 <= coi <= 1)

    def test_each_share_matches_the_path_formula(self):
        """Contra la fórmula de Wright escrita a mano: todos los pares de caminos que solo comparten al antepasado."""

        def routes(parents, start, target):
            if start == target:
                return [[start]]
            return [[start, *rest] for parent in parents.get(start, ()) for rest in routes(parents, parent, target)]

        rng = random.Random(7)
        for _round in range(40):
            parents, rank = {}, {}
            population = list(range(1, 13))
            for pid in population:
                rank[pid] = pid
                older = population[:pid - 1]
                if len(older) >= 2 and rng.random() < 0.85:
                    parents[pid] = tuple(rng.sample(older, 2))
            sire, dam = 11, 12
            calc = kinship.Kinship(parents, rank)
            found = {c.pigeon_id: c.contribution
                     for c in kinship.common_ancestors(parents, rank, calc, sire, dam)}
            expected = {}
            for ancestor in population:
                total = sum(0.5 ** (len(a) + len(b) - 1)
                            for a in routes(parents, sire, ancestor) for b in routes(parents, dam, ancestor)
                            if set(a) & set(b) == {ancestor})
                if total:
                    expected[ancestor] = total * (1 + calc.inbreeding(ancestor))
            self.assertEqual(set(found), set(expected))
            for ancestor, value in expected.items():
                self.assertAlmostEqual(found[ancestor], value, places=12)
