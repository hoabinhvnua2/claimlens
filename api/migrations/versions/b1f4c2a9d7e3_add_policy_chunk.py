"""add policy chunk with vector

Revision ID: b1f4c2a9d7e3
Revises: 9c02ac6148c8
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel
from pgvector.sqlalchemy import Vector

revision: str = "b1f4c2a9d7e3"
down_revision: Union[str, Sequence[str], None] = "9c02ac6148c8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Phải bật extension trước, nếu không PostgreSQL chưa biết kiểu "vector".
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "policy_chunk",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("policy_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("article", sa.Integer(), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("content", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("embedding_model", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
        sa.ForeignKeyConstraint(["policy_id"], ["policy.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("policy_id", "article"),
    )
    op.create_index(op.f("ix_policy_chunk_policy_id"), "policy_chunk", ["policy_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_policy_chunk_policy_id"), table_name="policy_chunk")
    op.drop_table("policy_chunk")
    # Không DROP EXTENSION: có thể bảng khác cũng đang dùng.
