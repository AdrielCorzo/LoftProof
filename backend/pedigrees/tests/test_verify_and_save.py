from io import BytesIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from PIL import Image

from accounts.models import User
from ledger.models import LedgerEntry
from ledger.services import verify_chain
from pedigrees import images
from pedigrees.models import Dispute, PedigreeUpload
from pedigrees.services import SaveError, save_upload
from pedigrees.verify import near, verify_tree
from loft.models import LoftBird, OwnershipClaim
from pigeons.models import BreedingDeclaration, DeclaredYoungster, Pigeon

V, P = Pigeon.LinkStatus.VERIFIED, Pigeon.LinkStatus.PENDING


class VerifyTreeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_politicas", verbosity=0)
        cls.me = User.objects.create_user("yo@example.com", "clave-segura-123", name="Yo", loft_name="Loft Yo")
        cls.vanroy = User.objects.create_user("vr@example.com", "clave-segura-123", name="Jan", loft_name="Van Roy")
        # Abuelos verificados → padre verificado (cadena).
        cls.gs = Pigeon.objects.create(ring="BE-18-6011245", name="Kanon", sex="M", owner=cls.vanroy, link_status=V)
        cls.gd = Pigeon.objects.create(ring="BE-18-6011302", name="Lady", sex="H", owner=cls.vanroy, link_status=V)
        cls.sire = Pigeon.objects.create(ring="BE-21-6040011", name="Storm", sex="M", owner=cls.vanroy,
                                         sire=cls.gs, dam=cls.gd, link_status=V)
        cls.dam = Pigeon.objects.create(ring="BE-21-6040055", name="Iskra", sex="H", owner=cls.vanroy, link_status=V)

    def upload(self, root_ring, nodes, user=None):
        return PedigreeUpload.objects.create(
            user=user or self.me, root={"ring": root_ring, "name": "Prueba", "sex": "M", "year": ""},
            nodes={k: {"ring": v, "name": ""} for k, v in nodes.items()}, status=PedigreeUpload.Status.VERIFIED,
        )

    def test_chain_and_new_and_pending(self):
        res = verify_tree({"ring": "BE-25-6100199", "year": "2025"},
                          {"S": {"ring": "BE-21-6040011"}, "D": {"ring": "BE-21-6040055"},
                           "SS": {"ring": "BE-18-6011245"}, "SD": {"ring": "BE-18-6011302"},
                           "DS": {"ring": "NL-17-1543210"}}, self.me)
        self.assertEqual(res["S"]["status"], "pend")  # nadie declaró al pichón todavía
        self.assertEqual(res["SS"]["status"], "auto")
        self.assertEqual(res["SS"]["explain"], "v_chain")
        self.assertEqual(res["DS"]["status"], "new")

    def test_custom_rings_are_accepted_and_kept_as_written(self):
        res = verify_tree({"ring": "Loft Yo 25/7", "year": "2025"},
                          {"S": {"ring": "KW020"}, "D": {"ring": "sin anilla"}}, self.me)
        self.assertEqual(res["S"]["status"], "new")
        self.assertIn(["v_custom", []], res["S"]["info"])
        self.assertEqual(res["D"]["status"], "ring")  # sin números no es una anilla
        upload = PedigreeUpload.objects.create(
            user=self.me, root={"ring": "LOFT-YO-25-7", "text": "Loft Yo 25/7", "name": "Prueba", "sex": "M", "year": "2025"},
            nodes={"S": {"ring": "KW-020", "text": "KW020", "name": ""}}, status=PedigreeUpload.Status.VERIFIED)
        upload.attested_at = timezone.now()
        upload.save()
        pigeon = save_upload(upload)
        self.assertEqual((pigeon.ring, pigeon.ring_display), ("LOFT-YO-25-7", "Loft Yo 25/7"))
        self.assertEqual((pigeon.sire.ring, pigeon.sire.ring_display), ("KW-020", "KW020"))

    def test_breeder_declaration_verifies_root(self):
        decl = BreedingDeclaration.objects.create(breeder=self.vanroy, season=2025, sire=self.sire, dam=self.dam)
        DeclaredYoungster.objects.create(declaration=decl, ring="BE 2025 6100101")
        res = verify_tree({"ring": "BE-25-6100101", "year": "2025"},
                          {"S": {"ring": "BE-21-6040011"}, "D": {"ring": "BE-21-6040055"}}, self.me)
        self.assertEqual(res["S"]["status"], "auto")
        self.assertEqual(res["S"]["explain"], "v_decl")
        # Si declaro otra madre, choca con la declaración del criador.
        res = verify_tree({"ring": "BE-25-6100101", "year": "2025"},
                          {"S": {"ring": "BE-21-6040011"}, "D": {"ring": "BE-18-6011302"}}, self.me)
        self.assertEqual(res["D"]["status"], "disp")
        self.assertIn(self.vanroy.pk, res["D"]["notify"])

    def test_conflict_typo_sex_and_age(self):
        res = verify_tree({"ring": "BE-21-6040011", "year": "2021"},
                          {"S": {"ring": "BE-18-6011246"},   # 1 dígito distinto del padre registrado
                           "D": {"ring": "BE-21-6040055"}},  # madre distinta de la registrada (Lady)
                          self.me)
        self.assertEqual(res["S"]["status"], "ring")
        self.assertEqual(res["S"]["issues"][0][1], "v_typo")
        self.assertEqual(res["D"]["status"], "disp")
        self.assertEqual(res["D"]["issues"][0][1], "v_conflict")
        res = verify_tree({"ring": "BE-25-6100150", "year": "2025"},
                          {"S": {"ring": "BE-21-6040055"},   # es hembra en el registro
                           "D": {"ring": "NL-26-1111111"}},  # más joven que el pichón
                          self.me)
        self.assertEqual(res["S"]["status"], "disp")
        self.assertEqual(res["S"]["issues"][0][1], "v_sex")
        self.assertEqual(res["D"]["status"], "ring")
        self.assertEqual(res["D"]["issues"][0][1], "v_age")

    def test_own_parents_verify(self):
        mine = Pigeon.objects.create(ring="CU-22-0001", name="Mío", sex="M", owner=self.me, link_status=P)
        res = verify_tree({"ring": "CU-25-0412", "year": "2025"}, {"S": {"ring": "CU-22-0001"}}, self.me)
        self.assertEqual(res["S"]["status"], "auto")
        self.assertEqual(res["S"]["explain"], "v_own")
        self.assertEqual(mine.ring, "CU-22-0001")

    def test_near(self):
        self.assertTrue(near("BE 2018 6011246", "BE-18-6011245"))
        self.assertFalse(near("BE-18-6011245", "BE-18-6011245"))
        self.assertFalse(near("BE-18-60112", "BE-18-6011245"))

    def test_save_creates_tree_ledger_and_scores(self):
        upload = self.upload("BE-25-6100199", {"S": "BE-21-6040011", "D": "BE-21-6040055", "DS": "NL-17-1543210",
                                               "DD": "NL-18-2000001"})
        pigeon = save_upload(upload)
        self.assertEqual(pigeon.owner, self.me)
        self.assertEqual(pigeon.sire, self.sire)
        self.assertEqual(pigeon.link_status, P)
        # La madre ya existía: no se le cambian los padres declarados por otro.
        self.dam.refresh_from_db()
        self.assertIsNone(self.dam.sire_id)
        self.assertTrue(Pigeon.objects.filter(ring="NL-17-1543210").exists())
        self.assertEqual(pigeon.attested_by, self.me)
        self.assertEqual(pigeon.attested_terms_version, 1)
        self.assertTrue(LedgerEntry.objects.filter(action="pedigree.attest", object_id=str(pigeon.pk)).exists())
        self.assertTrue(verify_chain().ok)
        upload.refresh_from_db()
        self.assertEqual(upload.status, PedigreeUpload.Status.SAVED)
        self.assertEqual(save_upload(upload), pigeon)  # repetir no duplica

    def test_new_ancestors_link_to_each_other(self):
        upload = self.upload("PL-25-0510021", {"S": "PL-21-0450077", "SS": "PL-18-0233118", "SD": "PL-18-0233119"})
        pigeon = save_upload(upload)
        sire = pigeon.sire
        self.assertEqual(sire.ring, "PL-21-0450077")
        self.assertEqual(sire.sire.ring, "PL-18-0233118")
        self.assertEqual(sire.dam.ring, "PL-18-0233119")
        self.assertEqual(sire.dam.sex, "H")

    def test_three_conflicts_send_account_to_review(self):
        for i in range(3):
            upload = self.upload(f"BE-21-604009{i}", {"S": "BE-18-6011245", "D": "BE-21-6040011"})  # padre macho como madre
            save_upload(upload)
        self.me.refresh_from_db()
        self.assertEqual(self.me.strikes, 3)
        self.assertEqual(self.me.status, User.Status.REVIEW)
        self.assertEqual(Dispute.objects.filter(upload__user=self.me, kind="disp").count(), 3)
        self.assertTrue(LedgerEntry.objects.filter(action="account.review").exists())
        with self.assertRaises(SaveError):
            save_upload(self.upload("BE-21-6040099", {"S": "BE-18-6011245"}))

    def test_ring_owned_by_someone_else_is_refused(self):
        with self.assertRaises(SaveError):
            save_upload(self.upload("BE-21-6040011", {"S": "NL-17-1543210"}))

    def test_unowned_pigeon_from_results_can_be_claimed(self):
        Pigeon.objects.create(ring="US-25-AU-2290", name="De resultados")
        pigeon = save_upload(self.upload("US-25-AU-2290", {"S": "US-21-AU-1180"}))
        self.assertEqual(pigeon.owner, self.me)
        self.assertEqual(Pigeon.objects.filter(ring="US-25-AU-2290").count(), 1)


    # ------------------------------------------------ «¿Cuáles tienes en tu palomar?»
    def mine(self):
        return set(LoftBird.objects.filter(user=self.me).values_list("pigeon__ring", flat=True))

    def test_without_a_list_only_the_main_pigeon_goes_to_the_loft(self):
        save_upload(self.upload("PL-25-0510021", {"S": "PL-21-0450077", "D": "PL-21-0450078"}))
        self.assertEqual(self.mine(), {"PL-25-0510021"})

    def test_only_the_chosen_pigeons_go_to_the_loft(self):
        upload = self.upload("PL-25-0510021", {"S": "PL-21-0450077", "D": "PL-21-0450078", "SS": "PL-18-0233118"})
        pigeon = save_upload(upload, loft_positions=["root", "S", "SS"])
        self.assertEqual(self.mine(), {"PL-25-0510021", "PL-21-0450077", "PL-18-0233118"})
        self.assertEqual(pigeon.sire.owner, self.me)  # anilla nueva marcada: pasa a ser de la cuenta
        self.assertIsNone(pigeon.dam.owner_id)  # la no marcada queda en el pedigrí, sin dueño
        self.assertEqual(sorted(upload.loft_added), ["PL-18-0233118", "PL-21-0450077", "PL-25-0510021"])
        self.assertEqual(upload.loft_skipped, [])
        self.assertTrue(LedgerEntry.objects.filter(action="loft.claim", object_id=str(pigeon.sire_id)).exists())
        self.assertTrue(verify_chain().ok)

    def test_main_pigeon_can_stay_out_of_the_loft(self):
        pigeon = save_upload(self.upload("PL-25-0510021", {"S": "PL-21-0450077"}), loft_positions=["S"])
        self.assertEqual(self.mine(), {"PL-21-0450077"})
        self.assertEqual(pigeon.owner, self.me)  # sigue siendo quien declaró el pedigrí

    def test_nothing_chosen_adds_nothing(self):
        save_upload(self.upload("PL-25-0510021", {"S": "PL-21-0450077"}), loft_positions=[])
        self.assertEqual(self.mine(), set())

    def test_pigeons_of_another_account_or_in_dispute_are_not_added(self):
        # Padre de Van Roy; el «abuelo» es un macho declarado como madre del padre → disputa.
        upload = self.upload("BE-25-6100199", {"S": "BE-21-6040011", "SD": "BE-18-6011245", "D": "NL-17-1543210"})
        save_upload(upload, loft_positions=["root", "S", "SD", "D", "XX", "../"])
        self.assertEqual(self.mine(), {"BE-25-6100199", "NL-17-1543210"})
        self.sire.refresh_from_db()
        self.assertEqual(self.sire.owner, self.vanroy)  # no se le quita a su dueño
        self.assertIn("BE-21-6040011", upload.loft_skipped)
        self.assertEqual(len(upload.loft_skipped), 2)

    def test_ancestor_from_results_of_another_loft_becomes_a_claim(self):
        imported = Pigeon.objects.create(ring="US-21-AU-1180", sex="M", owner_label="Otro Loft Lejano")
        save_upload(self.upload("US-25-AU-2290", {"S": "US-21-AU-1180"}), loft_positions=["root", "S"])
        imported.refresh_from_db()
        self.assertIsNone(imported.owner_id)  # lo decide un administrador
        self.assertTrue(OwnershipClaim.objects.filter(user=self.me, pigeon=imported).exists())
        self.assertIn("US-21-AU-1180", self.mine())

    def test_same_pigeon_twice_in_the_pedigree_is_added_once(self):
        save_upload(self.upload("PL-25-0510021", {"S": "PL-21-0450077", "SS": "PL-18-0233118",
                                                  "DS": "PL-18-0233118"}), loft_positions=["SS", "DS"])
        self.assertEqual(LoftBird.objects.filter(user=self.me, pigeon__ring="PL-18-0233118").count(), 1)

class ImageTests(TestCase):
    def _jpeg_with_gps(self, size=(3000, 2000)):
        img = Image.new("RGB", size, "white")
        exif = Image.Exif()
        exif[0x010F] = "PhoneMaker"  # fabricante
        exif[0x8825] = {1: "N", 2: (25.0, 46.0, 0.0)}  # GPS
        out = BytesIO()
        img.save(out, format="JPEG", exif=exif)
        out.seek(0)
        out.size = len(out.getvalue())
        return out

    def test_resizes_and_strips_metadata(self):
        result = images.prepare(self._jpeg_with_gps())
        with Image.open(BytesIO(result)) as img:
            self.assertEqual(max(img.size), 1568)
            self.assertEqual(len(img.getexif()), 0)

    def test_rejects_non_images(self):
        fake = BytesIO(b"%PDF-1.7 no es una imagen")
        fake.size = 24
        with self.assertRaises(images.ImageError):
            images.prepare(fake)
