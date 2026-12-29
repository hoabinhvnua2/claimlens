from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from claimlens.config import Settings, get_settings
from claimlens.main import app
from claimlens.models import Claim, LineItem, Policy
from claimlens.routers.claims import MAX_BYTES

PDF = b"%PDF-1.4 test"


@pytest.fixture
def upload_dir(client: TestClient, tmp_path: Path) -> Iterator[Path]:
    # Uploaded files go to a temporary folder. `client` clears the override afterwards.
    app.dependency_overrides[get_settings] = lambda: Settings(upload_dir=str(tmp_path))
    yield tmp_path


def test_list_is_empty(client: TestClient) -> None:
    response = client.get("/claims")

    assert response.status_code == 200
    assert response.json() == []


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
    assert "patient_name" not in body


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

    assert response.status_code == 201
    assert response.json()["status"] == "uploaded"
    assert response.json()["policy_id"] == "P-001"
    assert "file_path" not in response.json()
    [stored] = upload_dir.iterdir()
    assert stored.read_bytes() == PDF
    assert stored.name != "evil.pdf"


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
    stored.unlink()

    assert client.get(f"/claims/{claim_id}/file").status_code == 404
