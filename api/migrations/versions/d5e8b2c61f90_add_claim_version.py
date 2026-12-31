"""add claim version for optimistic locking

Revision ID: d5e8b2c61f90
Revises: c3a7d1f05b42
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d5e8b2c61f90"
down_revision: Union[str, Sequence[str], None] = "c3a7d1f05b42"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # server_default: các hồ sơ đã có cần một giá trị thì cột mới được NOT NULL.
    op.add_column("claim", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    op.drop_column("claim", "version")
