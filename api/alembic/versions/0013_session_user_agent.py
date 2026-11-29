"""refresh_tokens.user_agent for session listing

Revision ID: 0013
Revises: 0012
"""
from alembic import op
import sqlalchemy as sa

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("refresh_tokens", sa.Column("user_agent", sa.String(length=200), nullable=True))


def downgrade() -> None:
    op.drop_column("refresh_tokens", "user_agent")
