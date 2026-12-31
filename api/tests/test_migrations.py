"""Bảng khai báo trong models.py phải khớp với bảng do các migration tạo ra."""

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine


def test_models_match_migrations(engine: Engine, alembic_config: Config) -> None:
    # Báo lỗi nếu models.py đã đổi mà chưa có migration mới. Không cần assert: có lỗi là test hỏng.
    command.check(alembic_config)
