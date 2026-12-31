"""POST /claims/{id}/assess, với agent chạy bằng client giả."""

from datetime import date
from typing import Any

import httpx
import pytest
from anthropic import APIConnectionError
from fastapi.testclient import TestClient
from sqlmodel import Session
from test_agent import SEARCH, ScriptedAI, payout, submit
from test_retrieval import FakeEmbedder
from test_tools import HOSO_01, add_claim, add_clauses, add_policy, ids_of

from claimlens.ai import get_ai
from claimlens.embeddings import get_embedder
from claimlens.main import app
from claimlens.models import AuditLog, Claim, ClaimStatus


def use(ai: ScriptedAI) -> None:
    app.dependency_overrides[get_ai] = lambda: ai  # fixture client dọn lại sau test
    app.dependency_overrides[get_embedder] = FakeEmbedder


def approving() -> ScriptedAI:
    return ScriptedAI([SEARCH], [payout()], [submit("approve", "Đề xuất cho Lê Minh Khang")])


def ready_claim(session: Session, **changes: Any) -> Claim:
    add_policy(session)
    add_clauses(session)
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
    assert proposal["steps"][0] == {"tool": "search_policy", "ok": True}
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

    # before_turn chạy trước mỗi lượt của model giả, nên ném lỗi ở đây giống như mất mạng.
    def offline(number: int) -> None:
        raise APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))

    ai.before_turn = offline
    use(ai)

    response = client.post(f"/claims/{claim.id}/assess")

    assert response.status_code == 502
    assert response.json()["detail"] == "Dịch vụ AI không phản hồi, hãy thử lại"


def test_search_service_failure_is_a_502(client: TestClient, session: Session) -> None:
    claim = ready_claim(session)
    use(ScriptedAI([("search_policy", {"queries": ["suất ăn"]})]))

    class RateLimited(FakeEmbedder):
        def embed(self, texts, input_type):  # type: ignore[no-untyped-def]
            raise httpx.ConnectError("không nối được")

    app.dependency_overrides[get_embedder] = RateLimited

    response = client.post(f"/claims/{claim.id}/assess")

    assert response.status_code == 502
    assert "tìm điều khoản" in response.json()["detail"]


def test_agent_that_never_finishes_is_a_502(client: TestClient, session: Session) -> None:
    claim = ready_claim(session)
    use(ScriptedAI([("get_claim", {})]))

    response = client.post(f"/claims/{claim.id}/assess")

    assert response.status_code == 502
    assert "số bước" in response.json()["detail"]


# 409: trạng thái không cho phép. Dòng cuối của test đảm bảo bị từ chối thì không tốn tiền.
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


def test_cited_clauses_are_returned_and_old_proposals_still_load(
    client: TestClient, session: Session
) -> None:
    claim = ready_claim(session)
    bed = ids_of(claim)[1]
    use(ScriptedAI([SEARCH], [payout(bed)], [submit("approve", cite={2: [bed]})]))

    proposal = client.post(f"/claims/{claim.id}/assess").json()["proposal"]

    assert proposal["excluded"][0]["articles"] == [2]
    assert proposal["clauses"] == [{"article": 2, "title": "Loại trừ suất ăn"}]

    # Đề xuất ghi trước bài 19 không có clauses và articles.
    old = {
        "recommendation": "reject",
        "reason": "Cũ",
        "payout_vnd": 0,
        "excluded": [{"description": "Suất ăn", "amount_vnd": 1}],
        "steps": [],
        "version": 1,
    }
    session.add(AuditLog(claim_id=claim.id, action="ai_proposal", actor="agent", changes=old))
    session.commit()

    loaded = client.get(f"/claims/{claim.id}").json()["proposal"]
    assert loaded["clauses"] == []
    assert loaded["excluded"][0]["articles"] == []
