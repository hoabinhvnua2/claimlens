"""enable unaccent for keyword search

Revision ID: c3a7d1f05b42
Revises: b1f4c2a9d7e3
"""

from typing import Sequence, Union

from alembic import op

revision: str = "c3a7d1f05b42"
down_revision: Union[str, Sequence[str], None] = "b1f4c2a9d7e3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS unaccent")
