from django.db import migrations

# Append-only guard for audit_auditevent (SB-E01-106 T1c).
# UPDATE and DELETE are always refused. TRUNCATE is refused unless the session sets
# audit.allow_truncate = 'on' (only the test setup does, see backend/conftest.py).
# Limits: a database superuser or the table owner can drop these triggers, and any
# session can run SET. The real fix is a production app user with INSERT and SELECT
# only who does not own the table (separate backlog task).
# A purge after the retention window set by the PO (see the backlog change log)
# needs its own deliberate, reviewed migration, because DELETE is refused here.

FORWARD = [
    """
    CREATE FUNCTION audit_block_change() RETURNS trigger AS $$
    BEGIN
        RAISE EXCEPTION 'audit_auditevent is append-only: update and delete are refused';
    END;
    $$ LANGUAGE plpgsql
    """,
    """
    CREATE TRIGGER audit_no_update_delete
    BEFORE UPDATE OR DELETE ON audit_auditevent
    FOR EACH ROW EXECUTE FUNCTION audit_block_change()
    """,
    """
    CREATE FUNCTION audit_block_truncate() RETURNS trigger AS $$
    BEGIN
        IF current_setting('audit.allow_truncate', true) IS DISTINCT FROM 'on' THEN
            RAISE EXCEPTION 'audit_auditevent is append-only: truncate is refused';
        END IF;
        RETURN NULL;
    END;
    $$ LANGUAGE plpgsql
    """,
    """
    CREATE TRIGGER audit_no_truncate
    BEFORE TRUNCATE ON audit_auditevent
    FOR EACH STATEMENT EXECUTE FUNCTION audit_block_truncate()
    """,
]

REVERSE = [
    "DROP TRIGGER audit_no_truncate ON audit_auditevent",
    "DROP FUNCTION audit_block_truncate()",
    "DROP TRIGGER audit_no_update_delete ON audit_auditevent",
    "DROP FUNCTION audit_block_change()",
]


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
