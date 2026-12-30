"""POST /claims/{id}/assess, với agent chạy bằng client giả."""

from datetime import date
from typing import Any

import httpx
import pytest
from anthropic import APIConnectionError
from fastapi.testclient import TestClient
from sqlmodel import Session
from test_agent import ScriptedAI, payout, submit
from test_tools import HOSO_01, add_claim, add_policy

from claimlens.ai import get_ai
from claimlens.main import app
from claimlens.models import Claim, ClaimStatus


def use(ai: ScriptedAI) -> None:
    app.dependency_overrides[get_ai] = lambda: ai  # fixture client dọn lại sau test


def approving() -> ScriptedAI:
    return ScriptedAI([payout()], [submit("approve", "Đề xuất cho Lê Minh Khang")])


def ready_claim(session: Session, **changes: Any) -> Claim:
    add_policy(session)
    return add_claim(session, HOSO_01, **changes)


def test_assess_returns_and_keeps_the_proposal(client: TestClient, session: Session) -> None:
    claim = ready_claim(session)
    use(approving())

    response = client.post(f"/claims/{claim.id}/assess")

    assert response.status_code == 200
    proposal = response.json()["proposal"]
    assert proposal["recommendation"] == "approve"
    assert proposal["payout_vnd"] == 7_880_000
    assert proposal["outdated"] is False
    assert proposal["steps"][0] == {"tool": "calculate_payout", "ok": True}
    assert "Khang" not in response.text
    assert response.json()["status"] == "needs_review"  # agent không quyết định
    assert client.get(f"/claims/{claim.id}").json()["proposal"] == proposal


def test_proposal_is_outdated_after_an_edit_but_not_after_a_decision(
    client: TestClient, session: Session
) -> None:
    # Đủ mọi trường bắt buộc, để sau PATCH hồ sơ không có cảnh báo nào chặn "approve".
    claim = ready_claim(
        session,
        hospital="Bệnh viện A",
        diagnosis="Viêm ruột thừa",
        admission_date=date(2026, 11, 2),
        discharge_date=date(2026, 11, 6),
        total_vnd=10_350_000,
    )
    use(approving())
    client.post(f"/claims/{claim.id}/assess")

    edited = client.patch(f"/claims/{claim.id}", json={"version": 1, "diagnosis": "Cúm"})
    assert edited.json()["proposal"]["outdated"] is True

    use(approving())
    client.post(f"/claims/{claim.id}/assess")
    decided = client.post(
        f"/claims/{claim.id}/decision", json={"version": 2, "decision": "approved"}
    )
    assert decided.json()["proposal"]["outdated"] is False


def test_network_failure_is_a_502_with_a_message(client: TestClient, session: Session) -> None:
    claim = ready_claim(session)
    ai = approving()

    def offline(number: int) -> None:
        raise APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))

    ai.before_turn = offline
    use(ai)

    response = client.post(f"/claims/{claim.id}/assess")

    assert response.status_code == 502
    assert response.json()["detail"] == "Dịch vụ AI không phản hồi, hãy thử lại"


def test_agent_that_never_finishes_is_a_502(client: TestClient, session: Session) -> None:
    claim = ready_claim(session)
    use(ScriptedAI([("get_claim", {})]))

    response = client.post(f"/claims/{claim.id}/assess")

    assert response.status_code == 502
    assert "số bước" in response.json()["detail"]


@pytest.mark.parametrize("status", [ClaimStatus.APPROVED, ClaimStatus.FAILED])
def test_only_claims_waiting_for_review_are_assessed(
    client: TestClient, session: Session, status: ClaimStatus
) -> None:
    claim = ready_claim(session, status=status)
    ai = approving()
    use(ai)

    assert client.post(f"/claims/{claim.id}/assess").status_code == 409
    assert ai.requests == []


def test_assess_needs_a_key(client: TestClient, session: Session) -> None:
    claim = ready_claim(session)

    response = client.post(f"/claims/{claim.id}/assess", headers={"x-api-key": "sai"})

    assert response.status_code == 401
