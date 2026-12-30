"""add the date a policy takes effect

Revision ID: e7a3c9d41b08
Revises: d5e8b2c61f90
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e7a3c9d41b08"
down_revision: Union[str, Sequence[str], None] = "d5e8b2c61f90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Cho phép NULL: hợp đồng đã có chưa biết ngày này, và không được đoán.
    op.add_column("policy", sa.Column("effective_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("policy", "effective_date")
