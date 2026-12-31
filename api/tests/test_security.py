"""Đóng vai người tấn công: không key, key sai, tìm tên người bệnh trong response và log."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from claimlens.main import app
from claimlens.models import AuditLog, Claim, ClaimStatus

# Lấy danh sách route từ chính app, nên route mới thêm cũng tự được kiểm tra.
# Có hai "for": vòng ngoài qua từng đường dẫn, vòng trong qua từng phương thức (get, post...).
CLAIM_ROUTES = [
    (method.upper(), path.replace("{claim_id}", "1"))
    for path, operations in app.openapi()["paths"].items()
    if path.startswith("/claims")
    for method in operations
]
NAME = "Nguyen Van An"


def add_claim(session: Session, **fields: object) -> Claim:
    claim = Claim(file_path="a.pdf", media_type="application/pdf", patient_name=NAME, **fields)
    session.add(claim)
    session.commit()
    return claim


# Nếu danh sách rỗng, test bên dưới chạy 0 lần mà vẫn "xanh". Test này chặn việc đó.
def test_the_route_list_is_not_empty() -> None:
    assert len(CLAIM_ROUTES) == 7


# Hai parametrize chồng nhau: chạy mọi tổ hợp, 7 route x 3 key sai = 21 lần.
@pytest.mark.parametrize(("method", "path"), CLAIM_ROUTES)
@pytest.mark.parametrize("key", ["", "wrong", "key-an-and-more"])
def test_claim_routes_need_a_valid_key(
    client: TestClient, method: str, path: str, key: str
) -> None:
    response = client.request(method, path, headers={"x-api-key": key})

    assert response.status_code == 401


def test_health_needs_no_key(client: TestClient) -> None:
    assert client.get("/health", headers={"x-api-key": ""}).status_code == 200


def test_audit_log_records_who_did_it(client: TestClient, session: Session) -> None:
    claim = add_claim(session, status=ClaimStatus.NEEDS_REVIEW)

    client.patch(f"/claims/{claim.id}", json={"version": 1, "hospital": "B"})  # key mặc định: an
    client.post(
        f"/claims/{claim.id}/decision",
        json={"version": 2, "decision": "approved"},
        headers={"x-api-key": "key-binh"},
    )

    logs = session.exec(select(AuditLog)).all()
    assert [(log.action, log.actor) for log in logs] == [("edit", "an"), ("decision", "binh")]


def test_no_response_contains_the_full_name(client: TestClient, session: Session) -> None:
    claim = add_claim(session)

    for path in ["/claims", f"/claims/{claim.id}"]:
        assert NAME not in client.get(path).text


def test_request_log_has_no_name_key_or_query(
    client: TestClient, session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    claim = add_claim(session)

    # caplog bắt lại log; at_level: trong khối này bắt cả mức INFO (bình thường chỉ từ WARNING).
    with caplog.at_level(logging.INFO, logger="claimlens"):
        client.patch(
            f"/claims/{claim.id}?q=Binh", json={"version": 1, "patient_name": "Tran Thi Binh"}
        )
        client.get("/claims/NguyenVanAn")  # tên bị gõ vào URL

    # Chỉ xét log của app; log của thư viện test (httpx) ghi cả URL nhưng không chạy trên server.
    lines = [r.getMessage() for r in caplog.records if r.name.startswith("claimlens")]
    assert lines == [
        f"PATCH /claims/{{claim_id}} 200 claim={claim.id}",
        "GET /claims/{claim_id} 422 claim=-",
    ]


def test_server_error_logs_only_the_type(
    client: TestClient, session: Session, caplog: pytest.LogCaptureFixture, monkeypatch
) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise ValueError(f"loi co ten {NAME}")

    # Tạm thay Session.get bằng hàm luôn lỗi, để tạo ra lỗi 500 theo ý. Hết test tự trả lại.
    monkeypatch.setattr(Session, "get", broken)

    with caplog.at_level(logging.INFO):
        response = client.get("/claims/1")

    assert response.status_code == 500
    assert "error=ValueError" in caplog.text
    assert NAME not in caplog.text and NAME not in response.text
