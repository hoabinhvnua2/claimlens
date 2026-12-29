"""Tests run on PostgreSQL, in a separate database built by the Alembic migrations.

Start it first: `docker compose up -d db`. Set TEST_DATABASE_URL to use another one.
"""

# KHÁI NIỆM: fixture của pytest
# - Là gì: hàm chuẩn bị thứ test cần. Test chỉ việc khai báo tham số cùng tên. Gần giống
#   beforeEach/afterEach của Jest, phần sau yield là phần dọn dẹp.
# - Mạnh: dùng lại và ghép được. Yếu: phải tìm xem tham số từ đâu ra (thường ở conftest.py).
# - scope="session": chỉ chạy một lần cho cả lượt test, dùng cho việc tốn thời gian.
# - Vì sao ở đây: tạo database một lần, mỗi test có session riêng.
#
# KHÁI NIỆM: rollback bằng savepoint
# - Là gì: savepoint là "điểm đánh dấu" bên trong transaction.
# - Mạnh: nhanh, không phải xóa dữ liệu sau mỗi test. Yếu: không test được hai transaction
#   chạy song song.
# - Vì sao ở đây: route gọi commit() nhưng cuối test vẫn hủy được mọi thay đổi.
#
# KHÁI NIỆM: dependency_overrides
# - Là gì: thay một dependency bằng bản khác khi test, giống overrideProvider() của NestJS.

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine, make_url, text
from sqlmodel import Session, create_engine

from claimlens.config import get_settings
from claimlens.db import get_session
from claimlens.main import app

MIGRATIONS = Path(__file__).parents[1] / "migrations"


def database_url_for_tests() -> URL:
    if url := os.environ.get("TEST_DATABASE_URL"):
        return make_url(url)
    url_in_use = make_url(get_settings().database_url)
    return url_in_use.set(database=f"{url_in_use.database}_test")


def recreate_database(url: URL) -> None:
    # This drops the database, so refuse anything that is not clearly a test one.
    name = url.database or ""
    if not name.endswith("_test"):
        raise RuntimeError(f"Test database name must end in _test, got {name!r}")
    # CREATE and DROP DATABASE cannot run inside a transaction.
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    # Built here instead of from alembic.ini, so Alembic leaves logging alone.
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["database_url"] = database_url_for_tests().render_as_string(
        hide_password=False
    )
    return config


@pytest.fixture(scope="session")
def engine(alembic_config: Config) -> Iterator[Engine]:
    url = database_url_for_tests()
    recreate_database(url)
    command.upgrade(alembic_config, "head")
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    # Everything a test writes is rolled back. A commit() in the code under test
    # only releases a savepoint inside this outer transaction.
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()
