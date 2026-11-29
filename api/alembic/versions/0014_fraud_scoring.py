"""risk score, signals and review state on transactions

Revision ID: 0014
Revises: 0013
"""
from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("risk_score", sa.Integer(), server_default=sa.text("0"), nullable=False))
    op.add_column("transactions", sa.Column("risk_signals", sa.String(length=300), nullable=True))
    op.add_column("transactions", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("transactions", sa.Column("reviewed_by", sa.dialects.postgresql.UUID(as_uuid=True), nullable=True))


def downgrade() -> None:
    for c in ("reviewed_by", "reviewed_at", "risk_signals", "risk_score"):
        op.drop_column("transactions", c)
