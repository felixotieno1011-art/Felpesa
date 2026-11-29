"""ledger integrity: direction check + balanced entries enforced at commit

Revision ID: 0012
Revises: 0011
"""
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE ledger_entries ADD CONSTRAINT ck_ledger_entries_direction "
        "CHECK (direction IN ('debit','credit'))"
    )
    op.execute("""
        CREATE OR REPLACE FUNCTION check_ledger_balanced() RETURNS trigger AS $$
        DECLARE diff numeric;
        BEGIN
            SELECT COALESCE(SUM(CASE WHEN direction = 'debit' THEN amount ELSE -amount END), 0)
              INTO diff FROM ledger_entries WHERE transaction_id = NEW.transaction_id;
            IF diff <> 0 THEN
                RAISE EXCEPTION 'ledger entries for transaction % do not balance (diff %)',
                    NEW.transaction_id, diff;
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER trg_ledger_balanced
        AFTER INSERT OR UPDATE OF amount, direction, transaction_id ON ledger_entries
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION check_ledger_balanced();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_ledger_balanced ON ledger_entries")
    op.execute("DROP FUNCTION IF EXISTS check_ledger_balanced()")
    op.execute("ALTER TABLE ledger_entries DROP CONSTRAINT IF EXISTS ck_ledger_entries_direction")
