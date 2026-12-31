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
#
# KHÁI NIỆM: đối tượng giả (fake)
# - Là gì: object tự viết, có cùng "hình dạng" với cái thật ở phần code dùng tới. Giống mock
#   trong Jest, nhưng ở đây chỉ là vài class nhỏ.
# - Mạnh: test nhanh, miễn phí, tạo được lỗi theo ý. Yếu: không biết model thật trả lời ra sao;
#   việc đó phải đo bằng eval (bài 08).
# - Vì sao ở đây: test không được gọi mạng.

import os
import socket
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine, make_url, text
from sqlmodel import Session, create_engine

from claimlens.ai import get_ai
from claimlens.config import Settings, get_settings
from claimlens.db import get_session
from claimlens.main import app
from claimlens.schemas import ClaimData, ExtractedItem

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


LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}


# autouse=True: chạy cho MỌI test, không cần khai báo. Nếu một test quên dùng client giả thì nó
# hỏng ngay, thay vì âm thầm gọi Claude hay Voyage thật và tốn tiền.
# psycopg nối database bằng thư viện C (libpq) nên không đi qua đây.
@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    real_connect = socket.socket.connect

    def connect(sock: socket.socket, address: Any) -> Any:
        # Địa chỉ dạng (host, port, ...); socket kiểu khác (Unix) là một chuỗi đường dẫn.
        if isinstance(address, tuple) and address[0] not in LOCAL_HOSTS:
            raise RuntimeError("Test không được gọi ra mạng")
        return real_connect(sock, address)

    monkeypatch.setattr(socket.socket, "connect", connect)


# Key giả chỉ dùng trong test. Hai người để kiểm tra audit log ghi đúng tên.
TEST_KEYS = {"key-an": "an", "key-binh": "binh"}


class FakeAI:
    """Giả client.beta.messages.parse(). Test đổi câu trả lời bằng cách gán thuộc tính."""

    def __init__(self) -> None:
        self.data = ClaimData(
            patient_name="Nguyen Van An",
            hospital="Benh vien A",
            admission_date=None,
            discharge_date=None,
            diagnosis="Flu",
            total_vnd=500_000,
            line_items=[ExtractedItem(description="Room", amount_vnd=500_000)],
        )
        self.stop_reason = "end_turn"
        self.error: Exception | None = None  # gán lỗi để giả lập API hỏng
        self.requests: list[dict[str, Any]] = []  # ghi lại tham số để test kiểm tra
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **request: Any) -> SimpleNamespace:
        self.requests.append(request)
        if self.error:
            raise self.error
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            parsed_output=self.data,
            model="fake-model",
            usage=SimpleNamespace(input_tokens=100, output_tokens=20),
        )


@pytest.fixture
def fake_ai() -> FakeAI:
    return FakeAI()


@pytest.fixture
def client(session: Session, fake_ai: FakeAI) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_ai] = lambda: fake_ai
    app.dependency_overrides[get_settings] = lambda: Settings(reviewer_keys=TEST_KEYS)
    # Mặc định mọi request trong test là của "an". Test bảo mật tự đổi header.
    yield TestClient(app, headers={"x-api-key": "key-an"})
    app.dependency_overrides.clear()


@pytest.fixture
def upload_dir(client: TestClient, tmp_path: Path) -> Path:
    # File upload vào thư mục tạm (tmp_path là fixture có sẵn của pytest).
    # Fixture `client` sẽ gỡ override sau khi test xong.
    app.dependency_overrides[get_settings] = lambda: Settings(
        upload_dir=str(tmp_path), reviewer_keys=TEST_KEYS
    )
    return tmp_path
