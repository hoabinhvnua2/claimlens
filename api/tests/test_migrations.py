from alembic import command
from alembic.config import Config
from sqlalchemy import Engine


def test_models_match_migrations(engine: Engine, alembic_config: Config) -> None:
    # Raises if models.py changed without a new migration.
    command.check(alembic_config)
