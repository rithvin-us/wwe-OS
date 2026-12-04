"""Enforce append-only AuditLog immutability at the database level on PostgreSQL (A5)."""

from __future__ import annotations

from django.db import migrations

_CREATE_TRIGGER_SQL = """
CREATE OR REPLACE FUNCTION audit_log_enforce_immutability()
RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'AuditLog rows cannot be deleted.';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF OLD.id IS DISTINCT FROM NEW.id
           OR OLD.tenant_id IS DISTINCT FROM NEW.tenant_id
           OR OLD.actor_id IS DISTINCT FROM NEW.actor_id
           OR OLD.action IS DISTINCT FROM NEW.action
           OR OLD.module IS DISTINCT FROM NEW.module
           OR OLD.object_type IS DISTINCT FROM NEW.object_type
           OR OLD.object_id IS DISTINCT FROM NEW.object_id
           OR OLD.ip_address IS DISTINCT FROM NEW.ip_address
           OR OLD.user_agent IS DISTINCT FROM NEW.user_agent
           OR OLD.changes IS DISTINCT FROM NEW.changes
           OR OLD.chain_seq IS DISTINCT FROM NEW.chain_seq
           OR OLD.prev_hash IS DISTINCT FROM NEW.prev_hash
           OR OLD.entry_hash IS DISTINCT FROM NEW.entry_hash
           OR OLD.created_at IS DISTINCT FROM NEW.created_at
        THEN
            RAISE EXCEPTION 'AuditLog content is immutable; only archiving is allowed.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_log_immutable ON audit_log;
CREATE TRIGGER trg_audit_log_immutable
BEFORE UPDATE OR DELETE ON audit_log
FOR EACH ROW EXECUTE FUNCTION audit_log_enforce_immutability();
"""

_DROP_TRIGGER_SQL = """
DROP TRIGGER IF EXISTS trg_audit_log_immutable ON audit_log;
DROP FUNCTION IF EXISTS audit_log_enforce_immutability();
"""


def _install_trigger(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(_CREATE_TRIGGER_SQL)


def _drop_trigger(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(_DROP_TRIGGER_SQL)


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0003_auditchainhead_auditlog_chain_seq_and_more"),
    ]

    operations = [
        migrations.RunPython(_install_trigger, _drop_trigger),
    ]
