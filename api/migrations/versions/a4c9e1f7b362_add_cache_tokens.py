"""count cached tokens of model calls

Revision ID: a4c9e1f7b362
Revises: f2b8d6e4a017
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a4c9e1f7b362"
down_revision: Union[str, Sequence[str], None] = "f2b8d6e4a017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # server_default="0": các dòng đã có được ghi trước khi bật cache, nên đúng là 0.
    for name in ("cache_write_tokens", "cache_read_tokens"):
        op.add_column(
            "model_call", sa.Column(name, sa.Integer(), server_default="0", nullable=False)
        )


def downgrade() -> None:
    op.drop_column("model_call", "cache_read_tokens")
    op.drop_column("model_call", "cache_write_tokens")
