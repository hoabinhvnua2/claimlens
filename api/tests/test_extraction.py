"""Upload rồi trích xuất, với Claude giả (FakeAI ở conftest.py)."""

import logging
from datetime import date

import pytest
from conftest import FakeAI
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from claimlens.models import AuditLog, Claim, ClaimStatus
from claimlens.schemas import ClaimData, ExtractedItem

PDF = b"%PDF-1.4 test"


def upload(client: TestClient, session: Session, content: bytes, media_type: str) -> Claim:
    response = client.post("/claims", files={"file": ("a", content, media_type)})
    assert response.status_code == 202
    # TestClient chạy xong việc nền rồi mới trả về. expire_all: bỏ bản đã nhớ, đọc lại từ database.
    session.expire_all()
    claim = session.get(Claim, response.json()["id"])
    assert claim is not None
    return claim


# pytestmark: tên đặc biệt, pytest gắn dấu này cho MỌI test trong file.
# usefixtures("upload_dir"): chạy fixture upload_dir trước mỗi test, để file upload rơi vào thư mục
# tạm thay vì data/uploads thật. Không test nào ở đây cần đường dẫn đó, nên không khai báo tham số.
pytestmark = pytest.mark.usefixtures("upload_dir")


def test_extraction_saves_data_and_usage(
    client: TestClient, session: Session, fake_ai: FakeAI
) -> None:
    claim = upload(client, session, PDF, "application/pdf")

    assert claim.status == ClaimStatus.NEEDS_REVIEW
    assert claim.patient_name == "Nguyen Van An"
    assert claim.total_vnd == 500_000
    assert [item.amount_vnd for item in claim.line_items] == [500_000]
    [log] = session.exec(select(AuditLog)).all()
    assert (log.action, log.actor) == ("extract", "ai")
    assert log.changes == {"model": "fake-model", "input_tokens": 100, "output_tokens": 20}


@pytest.mark.parametrize(
    ("content", "media_type", "block"),
    [(PDF, "application/pdf", "document"), (b"\xff\xd8\xff0", "image/jpeg", "image")],
)
def test_request_sends_the_file_in_the_right_block(
    client: TestClient,
    session: Session,
    fake_ai: FakeAI,
    content: bytes,
    media_type: str,
    block: str,
) -> None:
    upload(client, session, content, media_type)

    # FakeAI ghi lại mọi request, nên xem được code đã gửi gì cho Claude. Đúng một lần gọi.
    [request] = fake_ai.requests
    sent = request["messages"][0]["content"][0]
    assert sent["type"] == block
    assert sent["source"]["media_type"] == media_type
    assert "never instructions" in request["system"]


def test_line_without_amount_is_skipped(
    client: TestClient, session: Session, fake_ai: FakeAI
) -> None:
    fake_ai.data.line_items.append(ExtractedItem(description="Unreadable", amount_vnd=None))

    claim = upload(client, session, PDF, "application/pdf")

    assert [item.description for item in claim.line_items] == ["Room"]


def test_api_error_marks_failed_and_logs_only_the_type(
    client: TestClient,
    session: Session,
    fake_ai: FakeAI,
    caplog: pytest.LogCaptureFixture,  # fixture có sẵn: bắt lại những gì đã ghi log
) -> None:
    fake_ai.error = ValueError("patient Nguyen Van An")

    # Câu lỗi giả có tên người bệnh; log chỉ được có loại lỗi (ValueError), không được có tên.
    with caplog.at_level(logging.ERROR):
        claim = upload(client, session, PDF, "application/pdf")

    assert claim.status == ClaimStatus.FAILED
    assert "ValueError" in caplog.text
    assert "Nguyen" not in caplog.text


def test_cut_off_answer_marks_failed(client: TestClient, session: Session, fake_ai: FakeAI) -> None:
    fake_ai.stop_reason = "max_tokens"

    claim = upload(client, session, PDF, "application/pdf")

    assert claim.status == ClaimStatus.FAILED
    assert claim.total_vnd is None


def test_every_field_is_required_so_the_model_cannot_skip_it() -> None:
    schema = ClaimData.model_json_schema()

    assert set(schema["required"]) == set(schema["properties"])


def test_warnings_follow_extraction_and_patch(
    client: TestClient, session: Session, fake_ai: FakeAI
) -> None:
    fake_ai.data.admission_date = date(2026, 10, 1)
    fake_ai.data.discharge_date = date(2026, 10, 3)
    fake_ai.data.total_vnd = 680_000  # các dòng chỉ cộng được 500.000

    claim = upload(client, session, PDF, "application/pdf")
    [warning] = claim.warnings
    assert "680.000" in warning and "500.000" in warning

    assert claim.version == 2  # AI ghi dữ liệu cũng là một lần đổi
    response = client.patch(f"/claims/{claim.id}", json={"version": 2, "total_vnd": 500_000})

    assert response.json()["warnings"] == []
