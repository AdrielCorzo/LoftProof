from io import BytesIO
from types import SimpleNamespace
from unittest import mock

from django.test import TestCase, override_settings
from PIL import Image, ImageDraw, ImageFilter

from accounts.models import User
from ledger.models import LedgerEntry
from loft import quality, services
from loft.models import LoftBird, OwnershipClaim, Pair, PigeonNote, SeasonBird
from loft.reader import read_records, tidy
from loft.services import LoftError
from pedigrees.services import root_ring_problem
from pedigrees.verify import AUTO, verify_tree
from pigeons.models import BreedingDeclaration, DeclaredYoungster, Pigeon


def page_jpeg(blur=0, lines=10, size=(1500, 1100), dark=False):
    img = Image.new("RGB", size, (245, 243, 236))
    draw = ImageDraw.Draw(img)
    for k in range(lines):
        draw.text((60, 60 + k * 80), f"Pareja {k + 1}: BE-24-61{k:05d} x NL-23-15{k:05d}", fill=(20, 20, 30))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if dark:
        img = img.point(lambda v: v // 8)
    out = BytesIO()
    img.save(out, format="JPEG", quality=85)
    return out.getvalue()


class LoftServiceTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana@example.com", "x" * 12, name="Ana Pérez", loft_name="Loft Sanabria")
        self.ben = User.objects.create_user("ben@example.com", "x" * 12, name="Ben", loft_name="Van Roy Duiven")
        self.season = services.season_for(self.ana, 2025)

    def test_season_year_limits(self):
        with self.assertRaises(LoftError):
            services.season_for(self.ana, 1900)
        self.assertEqual(services.season_for(self.ana, 2025).pk, self.season.pk)

    def test_add_bird_creates_owned_pigeon_and_tracks_it(self):
        entry, outcome = services.add_bird(self.season, "be 2021 6040011", name="Storm", sex="M")
        self.assertEqual(outcome, "new")
        pigeon = entry.pigeon
        self.assertEqual((pigeon.ring, pigeon.owner, pigeon.sex), ("BE-21-6040011", self.ana, "M"))
        self.assertTrue(LoftBird.objects.filter(user=self.ana, pigeon=pigeon).exists())
        self.assertTrue(LedgerEntry.objects.filter(action="loft.register").exists())
        with self.assertRaises(LoftError):
            services.add_bird(self.season, "NOT A RING")

    def test_other_accounts_pigeon_stays_private(self):
        other = Pigeon.objects.create(ring="NL-20-1111111", owner=self.ben)
        entry, outcome = services.add_bird(self.season, "NL-20-1111111", category=SeasonBird.Category.OTHER)
        self.assertEqual(outcome, "other")
        other.refresh_from_db()
        self.assertEqual(other.owner, self.ben)
        self.assertEqual(entry.category, SeasonBird.Category.OTHER)

    def test_unclaimed_from_results_claimed_only_when_loft_matches(self):
        mine = Pigeon.objects.create(ring="CU-24-0001", owner_label="LOFT SANABRIA")
        theirs = Pigeon.objects.create(ring="CU-24-0002", owner_label="Hermanos Díaz")
        _e, outcome = services.add_bird(self.season, "CU-24-0001")
        self.assertEqual(outcome, "claimed")
        mine.refresh_from_db()
        self.assertEqual(mine.owner, self.ana)
        _e, outcome = services.add_bird(self.season, "CU-24-0002")
        self.assertEqual(outcome, "request")
        theirs.refresh_from_db()
        self.assertIsNone(theirs.owner)
        self.assertTrue(OwnershipClaim.objects.filter(user=self.ana, pigeon=theirs, status="open").exists())
        services.add_bird(self.season, "CU-24-0002")  # no duplica el pedido
        self.assertEqual(OwnershipClaim.objects.filter(pigeon=theirs).count(), 1)
        # El mismo control vale al subir el pedigrí de esa anilla.
        self.assertIn("Hermanos Díaz", root_ring_problem("CU-24-0002", self.ana))

    def test_sex_conflict(self):
        Pigeon.objects.create(ring="BE-20-1000001", sex="H", owner=self.ana)
        with self.assertRaises(LoftError):
            services.add_pair(self.season, 1, "BE-20-1000001", "BE-20-1000002")

    def test_pair_with_own_birds_becomes_declaration_and_verifies_youngsters(self):
        pair, outcomes = services.add_pair(self.season, None, "BE-21-6040011", "BE-21-6040055")
        self.assertEqual((pair.number, outcomes), (1, {"sire": "new", "dam": "new"}))
        self.assertIsNotNone(pair.declaration)
        self.assertEqual(pair.declaration.season, 2025)
        self.assertEqual(SeasonBird.objects.filter(season=self.season, category="loft").count(), 2)
        entry, _o = services.add_youngster(pair, "BE 2025 6100101")
        young = entry.pigeon
        self.assertEqual((young.sire, young.dam, young.link_status), (pair.sire, pair.dam, Pigeon.LinkStatus.VERIFIED))
        self.assertEqual((entry.category, entry.pair), (SeasonBird.Category.YOUNG, pair))
        self.assertTrue(DeclaredYoungster.objects.filter(declaration=pair.declaration, ring="BE-25-6100101").exists())
        # Otro criador que suba el pedigrí del pichón queda verificado por la declaración.
        res = verify_tree({"ring": "BE-25-6100101", "year": "2025"},
                          {"S": {"ring": "BE-21-6040011"}, "D": {"ring": "BE-21-6040055"}}, self.ben)
        self.assertEqual(res["S"]["status"], AUTO)
        # Mismo par otra vez: devuelve la pareja existente; número repetido con otro par: error.
        again, _ = services.add_pair(self.season, 7, "BE-21-6040011", "BE-21-6040055")
        self.assertEqual(again.pk, pair.pk)
        with self.assertRaises(LoftError):
            services.add_pair(self.season, 1, "BE-21-6040077", "BE-21-6040088")
        self.assertEqual(services.next_pair_number(self.season), 2)

    def test_pair_with_foreign_bird_is_private(self):
        Pigeon.objects.create(ring="NL-20-2222222", sex="H", owner=self.ben)
        pair, outcomes = services.add_pair(self.season, 3, "BE-21-6040011", "NL-20-2222222")
        self.assertIsNone(pair.declaration)
        self.assertEqual(outcomes["dam"], "other")
        self.assertFalse(BreedingDeclaration.objects.exists())
        entry, _o = services.add_youngster(pair, "BE-25-6100102")
        self.assertEqual(entry.pigeon.link_status, Pigeon.LinkStatus.PENDING)

    def test_youngster_rules(self):
        pair, _ = services.add_pair(self.season, 1, "BE-21-6040011", "BE-21-6040055")
        sire2 = Pigeon.objects.create(ring="BE-19-1234567", sex="M")
        Pigeon.objects.create(ring="BE-25-7000001", sire=sire2, owner=self.ana)
        with self.assertRaises(LoftError):
            services.add_youngster(pair, "BE-25-7000001")  # ya tiene otro padre
        with self.assertRaises(LoftError):
            services.add_youngster(pair, "BE-20-7000002")  # más vieja que sus padres
        theirs = Pigeon.objects.create(ring="BE-25-7000003", owner=self.ben)
        services.add_youngster(pair, "BE-25-7000003")
        theirs.refresh_from_db()
        self.assertIsNone(theirs.sire)  # no se tocan los padres de una paloma de otra cuenta
        self.assertTrue(DeclaredYoungster.objects.filter(ring="BE-25-7000003").exists())

    def test_remove_pair_and_entries(self):
        pair, _ = services.add_pair(self.season, 1, "BE-21-6040011", "BE-21-6040055")
        entry, _ = services.add_youngster(pair, "BE-25-6100101")
        sire_entry = SeasonBird.objects.get(season=self.season, pigeon=pair.sire)
        with self.assertRaises(LoftError):
            services.remove_entry(sire_entry)
        services.remove_entry(SeasonBird.objects.get(pk=entry.pk))
        self.assertFalse(DeclaredYoungster.objects.exists())
        declaration_id = pair.declaration_id
        services.remove_pair(pair)
        self.assertFalse(Pair.objects.exists())
        self.assertFalse(BreedingDeclaration.objects.filter(pk=declaration_id).exists())
        self.assertTrue(LoftBird.objects.filter(user=self.ana).exists())  # siguen siendo «palomas que fueron mías»

    def test_notes_are_for_own_birds_and_change_status(self):
        entry, _ = services.add_bird(self.season, "BE-21-6040011")
        stranger = Pigeon.objects.create(ring="NL-20-3333333")
        with self.assertRaises(LoftError):
            services.add_note(self.ana, stranger, "sold", "x")
        with self.assertRaises(LoftError):
            services.add_note(self.ana, entry.pigeon, "other", "")
        services.add_note(self.ana, entry.pigeon, "sold", "A Juan, subasta")
        record = LoftBird.objects.get(user=self.ana, pigeon=entry.pigeon)
        self.assertEqual(record.status, LoftBird.Status.SOLD)
        services.add_note(self.ana, entry.pigeon, "other", "Sigue criando en su palomar")
        record.refresh_from_db()
        self.assertEqual(record.status, LoftBird.Status.SOLD)
        self.assertEqual(PigeonNote.objects.filter(user=self.ana).count(), 2)

    def test_same_loft(self):
        self.assertTrue(services.same_loft("Loft Sanabria", self.ana))
        self.assertTrue(services.same_loft("SANABRIA", self.ana))
        self.assertTrue(services.same_loft("Ana Pérez", self.ana))
        self.assertFalse(services.same_loft("Loft", self.ana))
        self.assertFalse(services.same_loft("De Vos", self.ana))


@override_settings(LOFT_PHOTO_MIN_SIDE=700, LOFT_PHOTO_MIN_BRIGHTNESS=40, LOFT_PHOTO_MIN_SHARPNESS=120)
class PhotoQualityTests(TestCase):
    def test_local_check(self):
        self.assertEqual(quality.check(page_jpeg()), "")
        self.assertEqual(quality.check(page_jpeg(lines=2)), "")  # pocas anillas pero nítidas
        self.assertEqual(quality.check(page_jpeg(blur=4)), "blurry")
        self.assertEqual(quality.check(page_jpeg(dark=True)), "dark")
        self.assertEqual(quality.check(page_jpeg(size=(500, 400))), "small")


class ReaderTests(TestCase):
    def test_tidy_blanks_doubtful_rings_and_keeps_them_as_written(self):
        data = tidy({"ok": True, "pairs": [
            {"no": "3", "sire": "BE 2021 6040011", "dam": "21-NL-15?3210", "young": ["BE 2025 6100101", "BE 2025 61001__"]},
            {"no": "x", "sire": "", "dam": "", "young": []},
        ], "birds": [{"ring": "CU 2024 0412", "name": "Rayo", "sex": "H"}, {"ring": "", "name": "", "sex": ""}]})
        self.assertEqual(data["pairs"][0], {"no": "3", "sire": "BE 2021 6040011", "dam": "",
                                            "young": ["BE 2025 6100101"]})
        self.assertEqual(data["pairs"][1]["no"], "")
        self.assertEqual(data["birds"], [{"ring": "CU 2024 0412", "name": "Rayo", "sex": "H"}])

    def _client(self, text):
        response = SimpleNamespace(content=[SimpleNamespace(type="text", text=text)],
                                   usage=SimpleNamespace(input_tokens=1500, output_tokens=200))
        return SimpleNamespace(messages=SimpleNamespace(create=mock.Mock(return_value=response)))

    @override_settings(ANTHROPIC_API_KEY="test")
    def test_read_records_outcomes(self):
        ok, problem, data, _ = read_records(b"x", client=self._client('{"ok":false,"problem":"glare","pairs":[],"birds":[]}'))
        self.assertEqual((ok, problem), (False, "glare"))
        ok, problem, data, _ = read_records(b"x", client=self._client('{"ok":true,"problem":"","pairs":[],"birds":[]}'))
        self.assertEqual((ok, problem), (False, "not_records"))
        ok, problem, data, _ = read_records(b"x", client=self._client(
            '{"ok":true,"pairs":[{"no":"1","sire":"?","dam":"","young":[]}],"birds":[]}'))
        self.assertEqual((ok, problem), (False, "blurry"))
        ok, problem, data, result = read_records(b"x", client=self._client(
            '{"ok":true,"pairs":[{"no":"1","sire":"BE 2021 6040011","dam":"","young":[]}],"birds":[]}'))
        self.assertTrue(ok)
        self.assertEqual(data["pairs"][0]["dam"], "")
        self.assertEqual(result.input_tokens, 1500)
