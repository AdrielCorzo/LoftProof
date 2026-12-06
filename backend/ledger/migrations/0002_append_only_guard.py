from django.db import migrations

GUARD = """
CREATE OR REPLACE FUNCTION ledger_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Las entradas del registro encadenado no se pueden borrar';
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id
       OR NEW.hash IS DISTINCT FROM OLD.hash
       OR NEW.prev_hash IS DISTINCT FROM OLD.prev_hash
       OR NEW.payload_hash IS DISTINCT FROM OLD.payload_hash
       OR NEW.created_at IS DISTINCT FROM OLD.created_at
       OR NEW.action IS DISTINCT FROM OLD.action
       OR NEW.actor_id IS DISTINCT FROM OLD.actor_id
       OR NEW.object_type IS DISTINCT FROM OLD.object_type
       OR OLD.redacted
       OR NOT NEW.redacted THEN
        RAISE EXCEPTION 'El registro encadenado solo admite añadir entradas o anonimizarlas';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER ledger_guard
BEFORE UPDATE OR DELETE ON ledger_ledgerentry
FOR EACH ROW EXECUTE FUNCTION ledger_guard();
"""

UNGUARD = """
DROP TRIGGER IF EXISTS ledger_guard ON ledger_ledgerentry;
DROP FUNCTION IF EXISTS ledger_guard();
"""


class Migration(migrations.Migration):
    """La base de datos impide borrar o editar entradas del registro; solo deja anonimizarlas."""

    dependencies = [("ledger", "0001_initial")]
    operations = [migrations.RunSQL(GUARD, UNGUARD)]
