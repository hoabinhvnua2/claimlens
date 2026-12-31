"""Các route /claims: danh sách, upload, file, PATCH và quyết định. Gọi qua API như trình duyệt."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from claimlens.models import AuditLog, Claim, ClaimStatus, LineItem, Policy
from claimlens.routers.claims import MAX_BYTES

# b"...": chuỗi byte, không phải chuỗi chữ. Mấy ký tự đầu là đủ để server nhận ra đây là PDF.
PDF = b"%PDF-1.4 test"


def test_list_is_empty(client: TestClient) -> None:
    response = client.get("/claims")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "counts": {}}


def test_list_is_filtered_and_paged_newest_first(client: TestClient, session: Session) -> None:
    # Tạo ba hồ sơ rồi gán cho ba biến. "_" là tên quy ước cho biến không dùng tới.
    old, middle, new = (add_claim(session, status=ClaimStatus.NEEDS_REVIEW) for _ in range(3))
    add_claim(session, status=ClaimStatus.APPROVED)

    query = {"status": "needs_review", "page_size": 2}
    first = client.get("/claims", params=query).json()
    # {**query, ...}: chép dict rồi thêm khóa, giống { ...query, page: 2 }.
    second = client.get("/claims", params={**query, "page": 2}).json()

    assert [c["id"] for c in first["items"]] == [new.id, middle.id]
    assert [c["id"] for c in second["items"]] == [old.id]
    assert first["total"] == 3
    assert first["counts"] == {"needs_review": 3, "approved": 1}


@pytest.mark.parametrize("query", [{"page": 0}, {"page_size": 1000}, {"status": "paid"}])
def test_list_rejects_bad_query(client: TestClient, query: dict) -> None:
    assert client.get("/claims", params=query).status_code == 422


def test_detail_hides_private_fields(client: TestClient, session: Session) -> None:
    claim = Claim(
        file_path="data/uploads/a.pdf",
        media_type="application/pdf",
        patient_name="Nguyen Van An",
        line_items=[LineItem(description="Room", amount_vnd=500_000)],
    )
    session.add(claim)
    session.commit()

    body = client.get(f"/claims/{claim.id}").json()

    assert body["line_items"] == [{"description": "Room", "amount_vnd": 500_000}]
    assert "file_path" not in body
    assert body["patient_name"] == "N*** V*** A***"


def test_missing_claim_returns_404(client: TestClient) -> None:
    assert client.get("/claims/999").status_code == 404


def test_upload_stores_file(client: TestClient, session: Session, upload_dir: Path) -> None:
    session.add(
        Policy(id="P-001", deductible_vnd=0, coverage_percent=100, annual_limit_vnd=1_000_000)
    )
    session.commit()

    response = client.post(
        "/claims",
        files={"file": ("../../evil.pdf", PDF, "application/pdf")},
        data={"policy_id": "P-001"},
    )

    assert response.status_code == 202
    assert response.json()["status"] == "uploaded"
    assert response.json()["policy_id"] == "P-001"
    assert "file_path" not in response.json()
    # iterdir(): các file trong thư mục. Phải có đúng một file, và tên không phải do client đặt.
    [stored] = upload_dir.iterdir()
    assert stored.read_bytes() == PDF
    assert stored.name != "evil.pdf"


# parametrize: chạy test này 3 lần, mỗi lần một file hỏng khác nhau (giống test.each của Jest).
# ids: tên của từng lần chạy, hiện ra khi test hỏng.
@pytest.mark.parametrize(
    ("content", "media_type", "status"),
    [
        (b"hello", "text/plain", 400),
        (b"hello", "application/pdf", 400),
        (b"%PDF" + b"0" * MAX_BYTES, "application/pdf", 413),
    ],
    ids=["wrong-type", "wrong-content", "too-large"],
)
def test_upload_rejects_bad_file(
    client: TestClient, upload_dir: Path, content: bytes, media_type: str, status: int
) -> None:
    response = client.post("/claims", files={"file": ("a.pdf", content, media_type)})

    assert response.status_code == status
    # File bị từ chối thì không được để lại gì trên đĩa.
    assert list(upload_dir.iterdir()) == []


def test_upload_rejects_unknown_policy(client: TestClient, upload_dir: Path) -> None:
    response = client.post(
        "/claims",
        files={"file": ("a.pdf", PDF, "application/pdf")},
        data={"policy_id": "P-999"},
    )

    assert response.status_code == 400
    assert list(upload_dir.iterdir()) == []


def upload_pdf(client: TestClient) -> int:
    response = client.post("/claims", files={"file": ("a.pdf", PDF, "application/pdf")})
    return response.json()["id"]


def test_file_returns_uploaded_bytes(client: TestClient, upload_dir: Path) -> None:
    claim_id = upload_pdf(client)

    response = client.get(f"/claims/{claim_id}/file")

    assert response.status_code == 200
    assert response.content == PDF
    assert response.headers["content-type"] == "application/pdf"


def test_file_of_missing_claim_returns_404(client: TestClient) -> None:
    assert client.get("/claims/999/file").status_code == 404


def test_file_removed_from_disk_returns_404(client: TestClient, upload_dir: Path) -> None:
    claim_id = upload_pdf(client)
    [stored] = upload_dir.iterdir()
    # unlink(): xóa file, để giả lập file bị mất.
    stored.unlink()

    assert client.get(f"/claims/{claim_id}/file").status_code == 404


def add_claim(session: Session, **fields: object) -> Claim:
    # **fields: nhận mọi tham số đặt tên thành một dict, giống ...rest của TypeScript.
    claim = Claim(file_path="a.pdf", media_type="application/pdf", **fields)
    session.add(claim)
    session.commit()
    return claim


def audit_logs(session: Session) -> list[AuditLog]:
    return list(session.exec(select(AuditLog)).all())


def test_patch_changes_sent_fields_and_logs_them(client: TestClient, session: Session) -> None:
    claim = add_claim(session, hospital="A", diagnosis="Flu", total_vnd=100)

    response = client.patch(
        f"/claims/{claim.id}", json={"version": 1, "total_vnd": 200, "admission_date": "2026-12-01"}
    )

    assert response.status_code == 200
    assert response.json()["total_vnd"] == 200
    assert response.json()["hospital"] == "A"  # không gửi thì giữ nguyên
    [log] = audit_logs(session)
    assert log.changes == {"total_vnd": ["100", "200"], "admission_date": [None, "2026-12-01"]}


def test_patch_null_clears_a_field(client: TestClient, session: Session) -> None:
    claim = add_claim(session, diagnosis="Flu")

    response = client.patch(f"/claims/{claim.id}", json={"version": 1, "diagnosis": None})

    assert response.json()["diagnosis"] is None


def test_patch_without_changes_writes_no_log(client: TestClient, session: Session) -> None:
    claim = add_claim(session, hospital="A")

    response = client.patch(f"/claims/{claim.id}", json={"version": 1, "hospital": "A"})

    assert response.status_code == 200
    assert response.json()["version"] == 1
    assert audit_logs(session) == []


def test_patch_masks_patient_name(client: TestClient, session: Session) -> None:
    claim = add_claim(session, patient_name="Nguyen Van An")

    body = {"version": 1, "patient_name": "Tran Thi Binh"}
    response = client.patch(f"/claims/{claim.id}", json=body)

    assert response.json()["patient_name"] == "T*** T*** B***"
    [log] = audit_logs(session)
    assert log.changes == {"patient_name": ["N*** V*** A***", "T*** T*** B***"]}


@pytest.mark.parametrize(
    "body", [{"status": "approved"}, {"total_vnd": -1}, {"patient_name": "N*** V*** A***"}]
)
def test_patch_rejects_bad_body(client: TestClient, session: Session, body: dict) -> None:
    claim = add_claim(session)

    response = client.patch(f"/claims/{claim.id}", json={"version": 1, **body})

    assert response.status_code == 422
    assert audit_logs(session) == []


@pytest.mark.parametrize("status", [ClaimStatus.APPROVED, ClaimStatus.REJECTED])
def test_patch_decided_claim_returns_409(
    client: TestClient, session: Session, status: ClaimStatus
) -> None:
    claim = add_claim(session, status=status)

    body = {"version": 1, "hospital": "B"}
    assert client.patch(f"/claims/{claim.id}", json=body).status_code == 409


def test_patch_moves_failed_claim_to_review(client: TestClient, session: Session) -> None:
    claim = add_claim(session, status=ClaimStatus.FAILED)
    url = f"/claims/{claim.id}"

    unchanged = client.patch(
        url, json={"version": 1, "hospital": None}
    )  # đang là None nên không đổi gì
    edited = client.patch(url, json={"version": 1, "hospital": "A"})

    assert unchanged.json()["status"] == "failed"
    assert edited.json()["status"] == "needs_review"
    assert edited.json()["warnings"] != []  # các ô còn thiếu vẫn được nhắc
    [log] = audit_logs(session)
    assert log.changes == {"hospital": [None, "A"], "status": ["failed", "needs_review"]}
    decision = {"version": 2, "decision": "rejected"}
    assert client.post(f"{url}/decision", json=decision).status_code == 200


def test_patch_missing_claim_returns_404(client: TestClient) -> None:
    assert client.patch("/claims/999", json={"version": 1}).status_code == 404


def test_decision_changes_status_once(client: TestClient, session: Session) -> None:
    claim = add_claim(session, status=ClaimStatus.NEEDS_REVIEW)
    url = f"/claims/{claim.id}/decision"

    first = client.post(url, json={"version": 1, "decision": "approved"})
    second = client.post(url, json={"version": 2, "decision": "rejected"})

    assert first.status_code == 200
    assert first.json()["status"] == "approved"
    assert second.status_code == 409
    [log] = audit_logs(session)  # lần bị từ chối không ghi log
    assert log.action == "decision"
    assert log.changes == {"status": ["needs_review", "approved"]}


def test_decision_masks_patient_name_in_note(client: TestClient, session: Session) -> None:
    claim = add_claim(session, status=ClaimStatus.NEEDS_REVIEW, patient_name="Nguyen Van An")

    response = client.post(
        f"/claims/{claim.id}/decision",
        json={"version": 1, "decision": "rejected", "note": "NGUYEN VAN AN thiếu giấy ra viện"},
    )

    assert response.status_code == 200
    [log] = audit_logs(session)
    assert log.changes["note"] == [None, "N*** V*** A*** thiếu giấy ra viện"]


def test_detail_shows_the_decision_and_its_note(client: TestClient, session: Session) -> None:
    claim = add_claim(session, status=ClaimStatus.NEEDS_REVIEW, patient_name="Nguyen Van An")
    url = f"/claims/{claim.id}"
    assert client.get(url).json()["decision"] is None

    body = {"version": 1, "decision": "rejected", "note": "Nguyen Van An thiếu giấy ra viện"}
    client.post(f"{url}/decision", json=body)
    response = client.get(url).json()

    assert response["decision"]["actor"] == "an"
    assert response["decision"]["note"] == "N*** V*** A*** thiếu giấy ra viện"
    assert response["patient_name"] == "N*** V*** A***"


def test_detail_masks_a_note_stored_before_masking_improved(
    client: TestClient, session: Session
) -> None:
    claim = add_claim(session, status=ClaimStatus.REJECTED, patient_name="Nguyễn Văn An")
    changes = {"status": ["needs_review", "rejected"], "note": [None, "Nguyen Van An thiếu giấy"]}
    session.add(AuditLog(claim_id=claim.id, action="decision", actor="an", changes=changes))
    session.commit()

    decision = client.get(f"/claims/{claim.id}").json()["decision"]

    assert decision["note"] == "N*** V*** A*** thiếu giấy"


def test_decision_requires_needs_review(client: TestClient, session: Session) -> None:
    claim = add_claim(session)  # trạng thái mặc định là uploaded

    body = {"version": 1, "decision": "approved"}
    response = client.post(f"/claims/{claim.id}/decision", json=body)

    assert response.status_code == 409
    assert audit_logs(session) == []


def test_decision_on_missing_claim_returns_404(client: TestClient) -> None:
    body = {"version": 1, "decision": "approved"}
    assert client.post("/claims/999/decision", json=body).status_code == 404


def test_stale_patch_keeps_the_first_reviewers_edit(client: TestClient, session: Session) -> None:
    claim = add_claim(session, total_vnd=6_800_000)
    url = f"/claims/{claim.id}"
    seen = client.get(url).json()["version"]  # hai người cùng mở bản này

    first = client.patch(url, json={"version": seen, "total_vnd": 6_080_000})
    second = client.patch(url, json={"version": seen, "total_vnd": 7_000_000})

    assert first.json()["version"] == seen + 1
    assert second.status_code == 409
    assert client.get(url).json()["total_vnd"] == 6_080_000
    [log] = audit_logs(session)  # lần bị từ chối không ghi log
    assert log.changes == {"total_vnd": ["6800000", "6080000"]}

    # Đọc lại bản mới rồi thì lưu được.
    retry = client.patch(url, json={"version": seen + 1, "total_vnd": 7_000_000})
    assert retry.status_code == 200


def test_decision_on_a_stale_version_is_refused(client: TestClient, session: Session) -> None:
    claim = add_claim(session, status=ClaimStatus.NEEDS_REVIEW, total_vnd=6_800_000)
    url = f"/claims/{claim.id}"
    client.patch(url, json={"version": 1, "total_vnd": 6_080_000})

    response = client.post(f"{url}/decision", json={"version": 1, "decision": "approved"})

    assert response.status_code == 409
    assert client.get(url).json()["status"] == "needs_review"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [("PATCH", "", {"hospital": "B"}), ("POST", "/decision", {"decision": "approved"})],
)
def test_version_is_required(
    client: TestClient, session: Session, method: str, path: str, body: dict
) -> None:
    claim = add_claim(session, status=ClaimStatus.NEEDS_REVIEW)

    assert client.request(method, f"/claims/{claim.id}{path}", json=body).status_code == 422
    assert audit_logs(session) == []
