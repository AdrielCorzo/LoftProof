from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from accounts.models import User
from ledger.models import LedgerEntry
from legal.models import PolicyAcceptance, PolicyVersion
from legal.services import accept, new_draft_from, pending_for, publish


class LegalTests(TestCase):
    def setUp(self):
        call_command("cargar_politicas", verbosity=0)
        self.user = User.objects.create_user("ana@example.com", "clave-segura-123", name="Ana")

    def test_loads_three_published_policies_once(self):
        self.assertEqual(PolicyVersion.objects.filter(published_at__isnull=False).count(), 3)
        call_command("cargar_politicas", verbosity=0)
        self.assertEqual(PolicyVersion.objects.count(), 3)
        terms = PolicyVersion.current("terms")
        self.assertEqual(terms.title_es, "Términos de uso")
        self.assertTrue(terms.body_es.startswith("## 1."))
        self.assertEqual(terms.placeholders(), [])
        self.assertIn("contact@loftproof.cloud", terms.body_es)
        self.assertNotIn("operado por", terms.body_es)
        self.assertEqual(LedgerEntry.objects.filter(action="policy.publish").count(), 3)

    def test_changed_docs_publish_a_minor_version(self):
        import shutil
        import tempfile
        from pathlib import Path

        from django.conf import settings
        from django.test import override_settings

        tmp = Path(tempfile.mkdtemp())
        for f in settings.LEGAL_DOCS_DIR.iterdir():
            shutil.copy(f, tmp / f.name)
        terms_file = tmp / "terminos.es.md"
        terms_file.write_text(terms_file.read_text(encoding="utf-8") + "\n\nPárrafo nuevo.\n", encoding="utf-8")
        with override_settings(LEGAL_DOCS_DIR=tmp):
            call_command("cargar_politicas", verbosity=0)
            call_command("cargar_politicas", verbosity=0)  # la segunda vez no publica nada
        shutil.rmtree(tmp)
        terms = PolicyVersion.current("terms")
        self.assertEqual(terms.version, 2)
        self.assertFalse(terms.requires_acceptance)
        self.assertEqual(terms.change_note_es, "Texto revisado.")
        self.assertEqual(PolicyVersion.current("privacy").version, 1)
        for policy in pending_for(self.user):
            accept(self.user, policy)
        self.assertEqual(pending_for(self.user), [])

    def test_published_policy_is_immutable(self):
        terms = PolicyVersion.current("terms")
        terms.body_es = "otro texto"
        with self.assertRaises(ValidationError):
            terms.save()

    def test_acceptance_and_material_change(self):
        self.assertEqual(len(pending_for(self.user)), 3)
        for policy in pending_for(self.user):
            accept(self.user, policy, ip="203.0.113.7", user_agent="test")
        self.assertEqual(pending_for(self.user), [])
        self.assertEqual(PolicyAcceptance.objects.count(), 3)
        self.assertEqual(LedgerEntry.objects.filter(action="policy.accept").count(), 3)

        # Corrección menor: no pide aceptar de nuevo.
        terms = PolicyVersion.current("terms")
        minor = new_draft_from(terms)
        minor.body_es += "\n\nCorrección menor."
        minor.save()
        publish(minor)
        self.assertEqual(pending_for(self.user), [])

        # Cambio importante: sí la pide.
        major = new_draft_from(minor)
        major.requires_acceptance = True
        major.save()
        publish(major)
        pending = pending_for(self.user)
        self.assertEqual([p.version for p in pending], [3])
        accept(self.user, pending[0])
        self.assertEqual(pending_for(self.user), [])
        self.assertEqual(PolicyAcceptance.objects.get(user=self.user, policy=major).text_hash, major.text_hash)
