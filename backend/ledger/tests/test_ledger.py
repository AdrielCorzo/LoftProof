from django.db import DatabaseError, connection, transaction
from django.test import TestCase

from accounts.models import User
from ledger.models import REDACTED, LedgerEntry
from ledger.services import append, redact, verify_chain


class LedgerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("criador@example.com", "clave-segura-123", name="Ana", loft_name="Loft Ana")

    def _three(self):
        append(action="test.a", summary="primera", actor=self.user, data={"n": 1})
        append(action="test.b", summary="segunda", data={"lista": [1, 2], "texto": "ñ"})
        return append(action="test.c", summary="tercera", actor=self.user, object_type="x", object_id="7")

    def test_chain_links_and_verifies(self):
        last = self._three()
        entries = list(LedgerEntry.objects.order_by("id"))
        self.assertEqual(entries[0].prev_hash, "0" * 64)
        self.assertEqual(entries[1].prev_hash, entries[0].hash)
        self.assertEqual(last.prev_hash, entries[1].hash)
        report = verify_chain()
        self.assertTrue(report.ok)
        self.assertEqual(report.checked, 3)
        self.assertEqual(entries[0].actor_label, "Loft Ana (%s)" % self.user.pk)

    def test_database_blocks_edit_and_delete(self):
        entry = self._three()
        for sql in (
            "UPDATE ledger_ledgerentry SET summary = 'cambiado' WHERE id = %s",
            "DELETE FROM ledger_ledgerentry WHERE id = %s",
        ):
            with self.subTest(sql=sql):
                with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
                    cursor.execute(sql, [entry.pk])
        with self.assertRaises(ValueError):
            entry.delete()
        with self.assertRaises(ValueError):
            entry.summary = "otro"
            entry.save()

    def test_redaction_keeps_chain_valid(self):
        self._three()
        first = LedgerEntry.objects.order_by("id").first()
        redact(first)
        first.refresh_from_db()
        self.assertTrue(first.redacted)
        self.assertEqual(first.summary, REDACTED)
        self.assertTrue(verify_chain().ok)

    def test_tampering_is_detected(self):
        self._three()
        second = LedgerEntry.objects.order_by("id")[1]
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("ALTER TABLE ledger_ledgerentry DISABLE TRIGGER ledger_guard")
            cursor.execute("UPDATE ledger_ledgerentry SET summary = 'falsificado' WHERE id = %s", [second.pk])
            cursor.execute("ALTER TABLE ledger_ledgerentry ENABLE TRIGGER ledger_guard")
        report = verify_chain()
        self.assertFalse(report.ok)
        self.assertEqual(report.first_bad_id, second.pk)
        self.assertEqual(report.checked, 1)
