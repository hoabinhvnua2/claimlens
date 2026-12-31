"""Agent với client giả: test quyết định model "nói" gì ở mỗi lượt, không gọi mạng."""

from types import SimpleNamespace
from typing import Any

import pytest
from anthropic.types.beta import BetaToolUseBlock
from sqlmodel import Session, select
from test_retrieval import FakeEmbedder
from test_tools import HOSO_01, add_claim, add_clauses, add_policy, ids_of

from claimlens.agent import MAX_STEPS, assess_claim
from claimlens.config import Settings
from claimlens.errors import ClaimError, StaleClaimError
from claimlens.models import AuditLog, Claim, ClaimStatus, PolicyChunk

Call = tuple[str, dict[str, Any]]  # (tên tool, tham số)


class ScriptedAI:
    """Mỗi lượt trả về phần tử kế tiếp của kịch bản: list lời gọi tool, hoặc một chuỗi chữ."""

    def __init__(self, *turns: list[Call] | str, stop_reason: str | None = None) -> None:
        self.turns = list(turns)
        self.stop_reason = stop_reason
        self.requests: list[dict[str, Any]] = []
        # lambda: hàm viết gọn, giống (number) => null. Mặc định không làm gì; test gán hàm khác.
        self.before_turn = lambda number: None  # test chen việc vào giữa hai lượt
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request: Any) -> SimpleNamespace:
        # list(...): chép lại, vì agent còn nối thêm vào chính list đó sau lời gọi này.
        self.requests.append(request | {"messages": list(request["messages"])})
        self.before_turn(len(self.requests))
        # Hết kịch bản thì lặp lại lượt cuối, để thử giới hạn số bước.
        turn = self.turns.pop(0) if len(self.turns) > 1 else self.turns[0]
        content: list[Any] = []
        if not isinstance(turn, str):
            content = [
                BetaToolUseBlock(type="tool_use", id=f"t{i}", name=name, input=arguments)
                for i, (name, arguments) in enumerate(turn)
            ]
        return SimpleNamespace(
            content=content,
            stop_reason=self.stop_reason or ("end_turn" if isinstance(turn, str) else "tool_use"),
            model="fake-model",
            usage=SimpleNamespace(
                input_tokens=100,
                output_tokens=20,
                cache_creation_input_tokens=50,
                cache_read_input_tokens=None,  # API trả None khi không có gì để đọc
            ),
        )


def submit(
    recommendation: str,
    reason: str = "Lý do",
    cite: dict[int, list[int]] | None = None,
    notes: list[int] | None = None,
) -> Call:
    """cite: số Điều -> id các dòng bị loại theo Điều đó. notes: số hồ sơ của ghi chú đã dùng."""
    citations = [{"article": n, "item_ids": ids} for n, ids in (cite or {}).items()]
    arguments = {
        "recommendation": recommendation,
        "reason": reason,
        "citations": citations,
        "note_claim_ids": notes or [],
    }
    return "submit_proposal", arguments


# CLAUSES có Điều 1 (phẫu thuật) và Điều 2 (suất ăn).
SEARCH: Call = ("search_policy", {"queries": ["suất ăn", "phẫu thuật"]})


def payout(*excluded: int) -> Call:
    return "calculate_payout", {"excluded_item_ids": list(excluded)}


def run(session: Session, ai: ScriptedAI, claim: Claim) -> Any:
    assert claim.id is not None
    if claim.policy_id and not session.exec(select(PolicyChunk)).first():
        add_clauses(session)
    return assess_claim(session, ai, FakeEmbedder(), Settings(), claim.id)  # type: ignore[arg-type]


# "[-1]" là phần tử cuối, giống .at(-1).
def last_result(ai: ScriptedAI) -> dict[str, Any]:
    """Kết quả tool cuối cùng model nhận được ở lượt gần nhất."""
    return ai.requests[-1]["messages"][-1]["content"][-1]


def proposals(session: Session) -> list[AuditLog]:
    return list(session.exec(select(AuditLog).where(AuditLog.action == "ai_proposal")))


def test_approval_with_payout_computed_by_code(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI(
        [("get_claim", {}), ("get_policy", {})], [SEARCH], [payout()], [submit("approve")]
    )

    result = run(session, ai, claim)

    assert result.recommendation == "approve"
    assert result.payout_vnd == 7_880_000
    assert [step.tool for step in result.steps] == [
        "get_claim",
        "get_policy",
        "search_policy",
        "calculate_payout",
        "submit_proposal",
    ]
    assert (result.input_tokens, result.output_tokens) == (400, 80)
    # Hai lời gọi của lượt đầu được trả lời trong cùng một message.
    assert len(ai.requests[1]["messages"][-1]["content"]) == 2
    [log] = proposals(session)
    assert log.actor == "agent"
    assert log.changes["payout_vnd"] == 7_880_000
    # Agent không đổi gì trên hồ sơ.
    assert claim.status == ClaimStatus.NEEDS_REVIEW
    assert claim.version == 1


def test_excluded_lines_are_recorded(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    bed = ids_of(claim)[1]
    ai = ScriptedAI([SEARCH], [payout(bed)], [submit("approve", cite={2: [bed], 1: []})])

    result = run(session, ai, claim)

    assert [(item.amount_vnd, item.articles) for item in result.excluded] == [(1_600_000, [2])]
    assert [(c.article, c.title) for c in result.clauses] == [
        (1, "Quyền lợi phẫu thuật"),
        (2, "Loại trừ suất ăn"),
    ]


# Mỗi dòng: (cảnh báo của hồ sơ, tool gọi trước khi nộp, đoạn phải có trong câu từ chối).
@pytest.mark.parametrize(
    ("warnings", "calls", "message"),
    [
        (["Tổng không khớp"], [payout()], "còn cảnh báo"),
        ([], [], "Phải gọi calculate_payout"),
    ],
)
def test_guardrail_refuses_approval(
    session: Session, warnings: list[str], calls: list[Call], message: str
) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01, warnings=warnings)
    ai = ScriptedAI([*calls, submit("approve")], [submit("needs_more_info")])

    result = run(session, ai, claim)

    assert result.recommendation == "needs_more_info"
    refused = last_result(ai)
    assert refused["is_error"] is True
    assert message in refused["content"]


def test_guardrail_refuses_approving_zero(session: Session) -> None:
    add_policy(session, deductible_vnd=99_000_000)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([SEARCH], [payout(), submit("approve")], [submit("reject")])

    assert run(session, ai, claim).recommendation == "reject"
    assert "bằng 0" in last_result(ai)["content"]


def test_model_can_correct_a_bad_call(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([SEARCH], [payout(999_999)], [payout()], [submit("approve")])

    result = run(session, ai, claim)

    assert [step.ok for step in result.steps] == [True, False, True, True]


def test_text_answer_is_asked_to_use_the_tool(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI("Tôi nghĩ nên duyệt.", [submit("needs_more_info")])

    run(session, ai, claim)

    assert "submit_proposal" in ai.requests[1]["messages"][-1]["content"]


def test_stops_after_the_step_limit(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([("get_claim", {})])

    # Agent PHẢI bỏ cuộc bằng ClaimError có chữ "số bước". Xem pytest.raises ở conftest.py.
    with pytest.raises(ClaimError, match="số bước"):
        run(session, ai, claim)

    assert len(ai.requests) == MAX_STEPS
    assert proposals(session) == []


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_cut_off_answer_runs_no_tool(session: Session, stop_reason: str) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([submit("needs_more_info")], stop_reason=stop_reason)

    with pytest.raises(ClaimError, match=stop_reason):
        run(session, ai, claim)

    assert proposals(session) == []


def test_claim_edited_while_the_agent_works(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([payout()], [submit("approve")])

    # Giả lập người duyệt sửa hồ sơ đúng lúc agent đang chờ model ở lượt 2.
    def edit(number: int) -> None:
        if number == 2:
            claim.version += 1
            session.commit()

    ai.before_turn = edit

    with pytest.raises(StaleClaimError):
        run(session, ai, claim)

    assert proposals(session) == []


def test_decided_claim_is_not_assessed(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01, status=ClaimStatus.APPROVED)
    ai = ScriptedAI([submit("approve")])

    with pytest.raises(ClaimError, match="chờ duyệt"):
        run(session, ai, claim)

    assert ai.requests == []  # không tốn tiền


def test_model_receives_the_clauses_it_searched_for(session: Session) -> None:
    add_policy(session)
    add_clauses(session)
    claim = add_claim(session, HOSO_01)
    search = ("search_policy", {"queries": ["suất ăn"]})
    ai = ScriptedAI([search], [submit("needs_more_info")])

    result = run(session, ai, claim)

    assert "Không chi trả suất ăn" in ai.requests[1]["messages"][-1]["content"][0]["content"]
    assert [step.ok for step in result.steps] == [True, True]


@pytest.mark.parametrize(
    ("cite", "message"),
    [
        ({99: ["bed"]}, "không có trong kết quả"),  # số Điều bịa
        ({}, "không có điều khoản"),  # loại trừ mà không dẫn nguồn
        ({2: ["bed", "blood"]}, "không bị loại"),  # dẫn cho dòng không bị loại
    ],
)
def test_guardrail_refuses_bad_citations(
    session: Session, cite: dict[int, list[str]], message: str
) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    # id do database sinh lúc chạy nên parametrize không biết trước. Ở trên chỉ ghi tên
    # "bed", "blood"; hai dòng này đổi tên thành id thật.
    ids = {"bed": ids_of(claim)[1], "blood": ids_of(claim)[2]}
    cited = {number: [ids[name] for name in names] for number, names in cite.items()}
    ai = ScriptedAI(
        [SEARCH],
        [payout(ids["bed"])],
        [submit("approve", cite=cited)],
        [submit("approve", cite={2: [ids["bed"]]})],
    )

    result = run(session, ai, claim)

    refused = ai.requests[3]["messages"][-1]["content"][0]
    assert refused["is_error"] is True
    assert message in refused["content"]
    assert result.excluded[0].articles == [2]


@pytest.mark.parametrize("recommendation", ["approve", "reject"])
def test_guardrail_refuses_deciding_without_reading_clauses(
    session: Session, recommendation: str
) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([payout()], [submit(recommendation)], [submit("needs_more_info")])

    assert run(session, ai, claim).recommendation == "needs_more_info"
    assert "search_policy" in last_result(ai)["content"]


def test_clause_cannot_be_cited_in_the_turn_that_searched_it(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    early = submit("needs_more_info", cite={2: []})
    ai = ScriptedAI([SEARCH, early], [submit("needs_more_info", cite={2: []})])

    result = run(session, ai, claim)

    assert [step.ok for step in result.steps] == [True, False, True]


def test_full_policy_mode_puts_every_clause_in_the_prompt(session: Session) -> None:
    add_policy(session)
    add_clauses(session)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None
    ai = ScriptedAI([submit("needs_more_info", cite={2: []})])

    result = assess_claim(
        session,
        ai,  # type: ignore[arg-type]
        FakeEmbedder(),
        Settings(),
        claim.id,
        full_policy=True,
    )

    assert "Không chi trả suất ăn" in ai.requests[0]["system"]
    assert "search_policy" not in [tool["name"] for tool in ai.requests[0]["tools"]]
    assert [clause.article for clause in result.clauses] == [2]


def test_guardrail_refuses_approval_without_an_effective_date(session: Session) -> None:
    add_policy(session, effective_date=None)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([SEARCH], [payout()], [submit("approve")], [submit("needs_more_info")])

    assert run(session, ai, claim).recommendation == "needs_more_info"
    assert "ngày hiệu lực" in last_result(ai)["content"]
