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
        self.assertEqual(PolicyVersion.objects.filter(published_at__isnull=False).count(), 4)
        call_command("cargar_politicas", verbosity=0)
        self.assertEqual(PolicyVersion.objects.count(), 4)
        rules = PolicyVersion.current("organizers")  # las normas de organizadores no se piden a los criadores
        self.assertEqual((rules.version, rules.requires_acceptance), (1, False))
        terms = PolicyVersion.current("terms")
        self.assertEqual(terms.title_es, "Términos de uso")
        self.assertTrue(terms.body_es.startswith("## 1."))
        self.assertEqual(terms.placeholders(), [])
        self.assertIn("contact@loftproof.com", terms.body_es)
        self.assertNotIn("operado por", terms.body_es)
        self.assertEqual(LedgerEntry.objects.filter(action="policy.publish").count(), 4)

    def test_changed_docs_publish_a_minor_version(self):
        import shutil
        import tempfile
        from pathlib import Path

        from django.conf import settings
        from django.test import override_settings

        from legal.management.commands.cargar_politicas import header_version

        tmp = Path(tempfile.mkdtemp())
        for f in settings.LEGAL_DOCS_DIR.iterdir():
            shutil.copy(f, tmp / f.name)
        (tmp / "cambio.json").unlink(missing_ok=True)  # sin nota planificada: es un cambio menor
        terms_file = tmp / "terminos.es.md"
        terms_file.write_text(terms_file.read_text(encoding="utf-8") + "\n\nPárrafo nuevo.\n", encoding="utf-8")
        with override_settings(LEGAL_DOCS_DIR=tmp):
            call_command("cargar_politicas", verbosity=0)
            call_command("cargar_politicas", verbosity=0)  # la segunda vez no publica nada
        shutil.rmtree(tmp)
        terms = PolicyVersion.current("terms")
        self.assertEqual(terms.version, header_version(settings.LEGAL_DOCS_DIR / "terminos.es.md"))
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


class PlannedChangeTests(TestCase):
    """docs/legal/cambio.json: nota y «importante» para la versión que se publica al desplegar."""

    def test_repo_policies_publish_the_header_version_with_the_planned_note(self):
        import json
        import shutil
        import tempfile
        from pathlib import Path

        from django.conf import settings
        from django.core.management import call_command
        from django.test import override_settings

        from legal.models import PolicyVersion
        from web.markdown import render_policy

        real = Path(settings.LEGAL_DOCS_DIR)
        old = Path(tempfile.mkdtemp())
        for path in real.glob("*.md"):  # una «versión 1» cualquiera, distinta de la actual
            (old / path.name).write_text("# " + path.stem + "\n\nVersión 1\n\n## 1. Antes\nTexto anterior.\n", encoding="utf-8")
        with override_settings(LEGAL_DOCS_DIR=old):
            call_command("cargar_politicas", verbosity=0, stdout=open("/dev/null", "w"))
        call_command("cargar_politicas", verbosity=0, stdout=open("/dev/null", "w"))
        plan = json.loads((real / "cambio.json").read_text(encoding="utf-8"))
        for kind in PolicyVersion.GENERAL:
            current = PolicyVersion.current(kind)
            self.assertEqual(current.version, plan["versiones"][kind], kind)
            self.assertEqual(current.requires_acceptance, plan["importante"])
            self.assertEqual(current.change_note_es, plan["nota_es"])
            self.assertLessEqual(len(plan["nota_es"]), 300)
            html, _toc = render_policy(current.body_es, "s")
            self.assertNotIn("###", html)
            self.assertNotIn("<mark>", html)
        sources = PolicyVersion.current("sources")
        self.assertIn("Ranking de parejas reproductoras", sources.body_es)
        self.assertIn("Breeding pair ranking", sources.body_en)
        self.assertIn("notas privadas", PolicyVersion.current("privacy").body_es)
        self.assertIn("Créditos y pagos", PolicyVersion.current("terms").body_es)
        self.assertIn("Credits and payments", PolicyVersion.current("terms").body_en)
        self.assertIn("Stripe", PolicyVersion.current("privacy").body_es)
        self.assertIn("código de verificación", sources.body_es)
        self.assertIn("más de 100 millas", sources.body_es)
        self.assertIn("anillas personalizadas", sources.body_es)
        self.assertIn("código de invitación", PolicyVersion.current("terms").body_es)
        self.assertIn("invitation code", PolicyVersion.current("privacy").body_en)
        self.assertIn("Training flights and shorter races are not imported", sources.body_en)
        shutil.rmtree(old, ignore_errors=True)

    def test_a_server_on_version_2_also_gets_the_planned_note(self):
        import json
        from pathlib import Path

        from django.conf import settings
        from django.core.management import call_command

        from legal.models import PolicyVersion
        from legal.services import new_draft_from, publish

        call_command("cargar_politicas", verbosity=0, stdout=open("/dev/null", "w"))
        for kind in PolicyVersion.GENERAL:  # el servidor ya estaba en la versión anterior a la planificada
            current = PolicyVersion.current(kind)
            plan = json.loads((Path(settings.LEGAL_DOCS_DIR) / "cambio.json").read_text(encoding="utf-8"))
            while current.version < plan["versiones"][kind] - 2:
                draft = new_draft_from(current)
                draft.body_es += "\n\nx"
                draft.save()
                publish(draft)
                current = PolicyVersion.current(kind)
            draft = new_draft_from(current)
            draft.body_es = "Texto viejo."
            draft.save()
            publish(draft)
        call_command("cargar_politicas", verbosity=0, stdout=open("/dev/null", "w"))
        for kind in PolicyVersion.GENERAL:
            current = PolicyVersion.current(kind)
            self.assertEqual(current.version, plan["versiones"][kind])
            self.assertEqual(current.requires_acceptance, plan["importante"])
