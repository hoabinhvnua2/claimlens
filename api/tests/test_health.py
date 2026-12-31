"""Test nhỏ nhất của dự án: gọi một route rồi xem trả lời. Cách đọc test: xem conftest.py."""

from fastapi.testclient import TestClient

from claimlens.main import app


def test_health() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
