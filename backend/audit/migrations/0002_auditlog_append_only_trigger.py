"""
Migration: Create PostgreSQL trigger to enforce AuditLog append-only behavior.
Prevents any UPDATE or DELETE on the audit_auditlog table at the DB level.
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("audit", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE OR REPLACE FUNCTION prevent_audit_log_modification()
            RETURNS TRIGGER AS $$
            BEGIN
                RAISE EXCEPTION 'AuditLog is append-only. UPDATE and DELETE are prohibited.';
            END;
            $$ LANGUAGE plpgsql;

            DROP TRIGGER IF EXISTS trg_audit_log_append_only ON audit_auditlog;
            CREATE TRIGGER trg_audit_log_append_only
                BEFORE UPDATE OR DELETE ON audit_auditlog
                FOR EACH ROW
                EXECUTE FUNCTION prevent_audit_log_modification();
            """,
            reverse_sql="""
            DROP TRIGGER IF EXISTS trg_audit_log_append_only ON audit_auditlog;
            DROP FUNCTION IF EXISTS prevent_audit_log_modification();
            """,
        ),
    ]