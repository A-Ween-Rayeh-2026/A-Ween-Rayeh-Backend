"""add token version to users

Signing out raises the user's token version, so tokens issued before it stop working.

Revision ID: 3a92315d06ff
Revises: bda4316bbddf
Create Date: 2026-12-30 19:41:12.821635

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3a92315d06ff"
down_revision: str | Sequence[str] | None = "bda4316bbddf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "token_version")
