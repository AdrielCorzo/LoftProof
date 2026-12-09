"""Desempate de los rankings (misma puntuación y confianza), solo por resultados y sin puestos compartidos.

- Misma competencia: gana la que quedó mejor en la última carrera que corrieron las dos.
- Competencias distintas: gana la de mejor resultado en su última carrera, según las palomas que compitieron.
"""
from datetime import date

from django.core.cache import cache
from django.test import TestCase

from pigeons import tiebreak
from pigeons.models import RANKING_FIELDS, RANKING_ORDER, PairScore, Pigeon
from races.models import Race, Result
from web import ranking

from .declare import declare, us


def race(name, field_size, day, tier="hotspot"):
    return Race.objects.create(name=name, date=day, country="US", tier=tier, field_size=field_size,
                               permission="allowed", source_status="imported")


def bird(ring, score=80.0, confidence=0.5, **extra):
    extra.setdefault("scored", True)
    return Pigeon.objects.create(ring=ring, score=score, score_confidence=confidence, **extra)


def ordered(qs, offset=0, limit=50):
    return tiebreak.rank_rows(qs, qs[offset:offset + limit], offset, limit, RANKING_FIELDS, tiebreak.pigeon_results)


class PigeonTiebreakTests(TestCase):
    def setUp(self):
        cache.clear()
        self.hotspot = race("Hot spot", 3000, date(2026, 9, 1))
        self.final = race("Final", 2000, date(2026, 10, 1), tier="final")

    def tearDown(self):
        cache.clear()

    def qs(self):
        return Pigeon.objects.order_by(*RANKING_ORDER)

    def test_same_derby_last_common_race_decides(self):
        a, b = bird("AU-25-0001"), bird("AU-25-0002")
        Result.objects.create(race=self.hotspot, pigeon=a, rank=10)
        Result.objects.create(race=self.hotspot, pigeon=b, rank=50)
        Result.objects.create(race=self.final, pigeon=a, rank=None)  # se perdió en la final
        Result.objects.create(race=self.final, pigeon=b, rank=30)
        rows = ordered(self.qs())
        self.assertEqual([r.pk for r in rows], [b.pk, a.pk])
        self.assertEqual([r.position for r in rows], [1, 2])  # nunca comparten puesto

    def test_same_derby_both_lost_goes_to_the_previous_common_race(self):
        a, b = bird("AU-25-0001"), bird("AU-25-0002")
        Result.objects.create(race=self.hotspot, pigeon=a, rank=50)
        Result.objects.create(race=self.hotspot, pigeon=b, rank=10)
        Result.objects.create(race=self.final, pigeon=a, rank=None)
        Result.objects.create(race=self.final, pigeon=b, rank=None)
        self.assertEqual([r.pk for r in ordered(self.qs())], [b.pk, a.pk])

    def test_different_competitions_last_race_with_field_size(self):
        derby, club = bird("AU-25-0001"), bird("AU-25-0002")
        Result.objects.create(race=self.final, pigeon=derby, rank=5)  # 5.º de 2.000
        Result.objects.create(race=race("Club", 200, date(2026, 10, 8), tier="club"), pigeon=club, rank=1)
        self.assertEqual([r.pk for r in ordered(self.qs())], [derby.pk, club.pk])

    def test_mid_table_in_a_big_race_loses_to_a_top_result_in_a_small_one(self):
        derby, club = bird("AU-25-0001"), bird("AU-25-0002")
        Result.objects.create(race=self.final, pigeon=derby, rank=1000)  # mitad de tabla de 2.000
        Result.objects.create(race=race("Club", 200, date(2026, 10, 8), tier="club"), pigeon=club, rank=10)
        self.assertEqual([r.pk for r in ordered(self.qs())], [club.pk, derby.pk])

    def test_ring_never_decides(self):
        low_ring, high_ring = bird("AU-25-0001"), bird("AU-25-0999")
        Result.objects.create(race=self.final, pigeon=low_ring, rank=40)
        Result.objects.create(race=self.final, pigeon=high_ring, rank=3)
        self.assertEqual([r.pk for r in ordered(self.qs())], [high_ring.pk, low_ring.pk])

    def test_score_still_comes_first(self):
        better, tied = bird("AU-25-0001", score=90.0), bird("AU-25-0002")
        Result.objects.create(race=self.final, pigeon=tied, rank=1)
        self.assertEqual([r.pk for r in ordered(self.qs())], [better.pk, tied.pk])

    def test_a_tie_across_two_pages_keeps_each_pigeon_once(self):
        birds = [bird(f"AU-25-00{i}") for i in range(1, 5)]
        for rank, pigeon in zip((40, 30, 20, 10), birds):  # el orden de alta es el contrario al de resultados
            Result.objects.create(race=self.final, pigeon=pigeon, rank=rank)
        first, second = ordered(self.qs(), 0, 2), ordered(self.qs(), 2, 2)
        self.assertEqual([r.pk for r in first + second], [b.pk for b in reversed(birds)])
        self.assertEqual([r.position for r in first + second], [1, 2, 3, 4])

    def test_small_races_do_not_count(self):
        a, b = bird("AU-25-0001"), bird("AU-25-0002")
        Result.objects.create(race=race("Club pequeño", 60, date(2026, 10, 8), tier="club"), pigeon=a, rank=1)
        Result.objects.create(race=self.final, pigeon=b, rank=1500)
        self.assertEqual([r.pk for r in ordered(self.qs())], [b.pk, a.pk])


class PairTiebreakTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_tied_pairs_ordered_by_their_youngsters_and_never_share_position(self):
        final = race("Final", 2000, date(2026, 10, 1), tier="final")
        pairs = []
        for i, rank in enumerate((60, 4)):
            sire = Pigeon.objects.create(ring=f"AU-24-10{i}", sex="M", link_status="verified")
            dam = Pigeon.objects.create(ring=f"AU-24-20{i}", sex="H", link_status="verified")
            kid = Pigeon.objects.create(ring=f"AU-26-30{i}", sire=sire, dam=dam, link_status="verified")
            declare(sire, dam, [kid], 2026, on=date(2026, 2, 1))
            Result.objects.create(race=final, pigeon=kid, rank=rank)
            pairs.append(PairScore.objects.create(sire=sire, dam=dam, region=us(), year=0, age="all", score=70.0,
                                                  confidence=0.5, children_competed=2, complete=True))
        qs = ranking.ranked(us(), 0, listing=ranking.OPEN)
        rows = ranking.page(qs, 1)["rows"]
        self.assertEqual([r.pk for r in rows], [pairs[1].pk, pairs[0].pk])  # su pichón fue 4.º en la final
        self.assertEqual([r.position for r in rows], [1, 2])
        self.assertEqual(ranking.position(pairs[0], listing=ranking.OPEN), 2)
        self.assertEqual(ranking.position(pairs[1], listing=ranking.OPEN), 1)
