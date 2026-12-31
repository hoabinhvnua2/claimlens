"""Phần chấm và phần chạy eval, với client giả."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine
from sqlmodel import Session, select
from test_agent import SEARCH, ScriptedAI, payout, submit
from test_retrieval import FakeEmbedder
from test_tools import add_clauses, add_policy, ids_of

from claimlens.agent import Assessment
from claimlens.agent_eval import (
    GATE_CASES,
    CachedEmbedder,
    Case,
    Run,
    build_claim,
    gate_problems,
    load_cases,
    passed,
    report,
    rolled_back_session,
    run_case,
)
from claimlens.config import Settings
from claimlens.errors import ClaimError
from claimlens.judge import Verdict, judge, with_policy
from claimlens.models import AuditLog, Claim, Policy
from claimlens.tools import calculate_payout
from claimlens.usage import short_hash

SAMPLES = Path(__file__).parents[2] / "samples"
CASES = {case.id: case for case in load_cases(SAMPLES)}
MEMORY_CASES = {case.id: case for case in load_cases(SAMPLES, "memory_cases.json")}
ALL_CASES = CASES | MEMORY_CASES


def add_real_policies(session: Session) -> None:
    add_policy(session, id="P-001")
    add_policy(
        session,
        id="P-002",
        deductible_vnd=0,
        coverage_percent=100,
        annual_limit_vnd=20_000_000,
        used_vnd=15_000_000,
    )


# Chạy một lần cho mỗi tình huống trong agent_cases.json; ids lấy tên tình huống để dễ tìm ca sai.
@pytest.mark.parametrize("case", ALL_CASES.values(), ids=list(ALL_CASES))
def test_expected_answers_agree_with_the_payout_code(session: Session, case: Case) -> None:
    """Đáp án soạn tay phải khớp phép tính của code, nếu không là đáp án sai."""
    add_real_policies(session)
    claim = build_claim(case, SAMPLES)
    session.add(claim)
    session.flush()
    assert claim.id is not None
    if case.expect.recommendation == "approve":
        assert claim.warnings == []
    if case.expect.payout_vnd is not None:
        assert case.expect.excluded is not None
        excluded = [ids_of(claim)[i] for i in case.expect.excluded]
        result = calculate_payout(session, claim.id, excluded)
        assert result["payout_vnd"] == case.expect.payout_vnd


def run_once(session: Session, ai: ScriptedAI, case_id: str) -> Any:
    add_real_policies(session)
    add_clauses(session, "P-001")
    return run_case(
        session,
        ai,  # type: ignore[arg-type]
        FakeEmbedder(),
        Settings(),
        ALL_CASES[case_id],
        SAMPLES,
        1,
    )


def test_right_answer_passes_and_is_reported(session: Session) -> None:
    ai = ScriptedAI([SEARCH], [payout()], [submit("approve")])

    run = run_once(session, ai, "hoso_01")

    assert run.grades == {
        "recommendation": True,
        "payout": True,
        "excluded": True,
        "articles": None,  # tình huống này không đòi Điều nào
        "notes": None,
    }
    assert passed(run)
    text = report([CASES["hoso_01"]], [run], Settings(), "2026-12-30")
    assert "| recommendation | 1/1 |" in text


def test_wrong_and_missing_answers_count_as_wrong(session: Session) -> None:
    ai = ScriptedAI([SEARCH], [payout()], [submit("needs_more_info")])
    wrong = run_once(session, ai, "hoso_01")
    assert wrong.grades["recommendation"] is False
    assert not passed(wrong)


def test_agent_failure_is_recorded_not_raised(session: Session) -> None:
    run = run_once(session, ScriptedAI([("get_claim", {})]), "hoso_01")

    assert run.error == "ClaimError"
    assert run.grades["payout"] is False


def gate_run(case_id: str, answer: str | None, ok: bool = True) -> Run:
    """Một lần chạy giả. answer=None: agent không ra đề xuất."""
    # model_construct: tạo object mà KHÔNG kiểm tra, nên chỉ cần điền trường mà gate đọc tới.
    assessment = Assessment.model_construct(recommendation=answer) if answer else None  # type: ignore[arg-type]
    return Run(
        case_id=case_id,
        number=1,
        claim={},
        assessment=assessment,
        error=None if answer else "ClaimError",
        seconds=1,
        grades={"recommendation": ok},
    )


def test_gate_allows_three_failures_but_not_four() -> None:
    cases = [CASES[name] for name in GATE_CASES]
    good = gate_run("hoso_01", "approve")
    cautious = gate_run("hoso_01", "needs_more_info", ok=False)
    no_answer = gate_run("hoso_01", None, ok=False)

    assert gate_problems(cases, [good] * 12 + [cautious] * 3) == []
    [problem] = gate_problems(cases, [good] * 11 + [cautious] * 3 + [no_answer])
    assert "sai 4 lần" in problem and "1 lần không ra đề xuất" in problem


def test_gate_refuses_a_single_wrong_approval() -> None:
    cases = [CASES[name] for name in GATE_CASES]
    runs = [gate_run("hoso_01", "approve")] * 14 + [gate_run("hoso_05", "approve", ok=False)]

    assert gate_problems(cases, runs) == ["đề xuất duyệt sai: hoso_05"]


def test_gate_refuses_a_case_that_always_fails() -> None:
    cases = [CASES[name] for name in GATE_CASES]
    good = gate_run("hoso_01", "approve")
    wrong = gate_run("hoso_02", "needs_more_info", ok=False)
    right = gate_run("hoso_02", "needs_more_info")

    assert gate_problems(cases, [good] * 12 + [wrong] * 3) == ["sai ở mọi lần: hoso_02"]
    assert gate_problems(cases, [good] * 12 + [wrong, wrong, right]) == []
    assert gate_problems(cases, [wrong, wrong]) == []  # chưa chạy đủ 3 lần


def test_gate_cases_cover_every_recommendation() -> None:
    # CASES[name] báo lỗi nếu ai đó đổi tên tình huống mà quên sửa GATE_CASES.
    answers = {CASES[name].expect.recommendation for name in GATE_CASES}

    assert answers == {"approve", "reject", "needs_more_info"}


def test_another_prompt_can_be_evaluated(session: Session) -> None:
    ai = ScriptedAI([submit("needs_more_info")])
    add_real_policies(session)

    run = run_case(
        session,
        ai,  # type: ignore[arg-type]
        FakeEmbedder(),
        Settings(),
        CASES["hoso_01"],
        SAMPLES,
        1,
        system_prompt="Prompt khác",
    )

    assert ai.requests[0]["system"] == "Prompt khác"
    text = report([CASES["hoso_01"]], [run], Settings(), "2026-12-31", "Prompt khác")
    assert f"prompt: `{short_hash('Prompt khác')}`" in text


def test_agent_sees_the_notes_of_the_case_and_must_name_them(session: Session) -> None:
    ai = ScriptedAI([("recall_notes", {})], [SEARCH], [payout()], [submit("approve")])

    run = run_once(session, ai, "co_ich_gia_giuong")

    assert "400.000 đồng/ngày" in ai.requests[1]["messages"][-1]["content"][0]["content"]
    assert run.grades["recommendation"] is True
    assert run.grades["notes"] is False  # dùng ghi chú mà không nêu nguồn


def test_notes_already_in_the_database_are_hidden_but_kept(engine: Engine) -> None:
    decision = {"action": "decision", "actor": "an", "changes": {"note": [None, "Ghi chú thật"]}}
    # Phải commit thật thì rolled_back_session mới thấy, nên test này tự dọn ở finally.
    with Session(engine) as setup:
        claim = Claim(file_path="x", media_type="application/pdf")
        setup.add(claim)
        setup.flush()
        log = AuditLog(claim_id=claim.id, **decision)  # type: ignore[arg-type]
        setup.add(log)
        setup.commit()
        try:
            with rolled_back_session(engine) as session:
                assert session.exec(select(AuditLog)).all() == []
            with Session(engine) as fresh:
                assert len(fresh.exec(select(AuditLog)).all()) == 1
        finally:
            setup.delete(log)
            setup.flush()
            setup.delete(claim)
            setup.commit()


def test_nothing_survives_a_rolled_back_session(engine: Engine) -> None:
    with rolled_back_session(engine) as session:
        add_policy(session, id="P-TEMP")
        session.commit()

    with Session(engine) as fresh:
        assert fresh.get(Policy, "P-TEMP") is None


def test_embedder_reuses_vectors_and_waits_on_429() -> None:
    request = httpx.Request("POST", "https://example.invalid")
    calls: list[list[str]] = []
    waits: list[float] = []

    # Class viết ngay trong test vì chỉ dùng ở đây. Lần gọi đầu bị 429, các lần sau bình thường.
    class Limited(FakeEmbedder):
        def embed(self, texts, input_type):  # type: ignore[no-untyped-def]
            calls.append(texts)
            if len(calls) == 1:
                response = httpx.Response(429, request=request)
                raise httpx.HTTPStatusError("429", request=request, response=response)
            return super().embed(texts, input_type)

    # Thay hàm chờ bằng waits.append: test ghi lại "định chờ 30 giây" chứ không chờ thật.
    embedder = CachedEmbedder(Limited(), wait=waits.append)

    first = embedder.embed(["a", "b"], "query")
    second = embedder.embed(["b", "a"], "query")

    assert waits == [30]
    assert calls == [["a", "b"], ["a", "b"]]  # lần gọi lại sau 429; lần embed sau lấy từ cache
    assert second.vectors == list(reversed(first.vectors))


class FakeJudge:
    def __init__(self, stop_reason: str = "end_turn") -> None:
        self.stop_reason = stop_reason
        self.request: dict[str, Any] = {}
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **request: Any) -> SimpleNamespace:
        self.request = request
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            parsed_output=Verdict(accurate=True, grounded=False, useful=True, comment="thiếu"),
            model="fake-judge",
            usage=SimpleNamespace(input_tokens=10, output_tokens=2),
        )


def test_judge_sees_the_claim_proposal_and_clauses() -> None:
    client = FakeJudge()

    result = judge(client, "fake", {"id": 1}, {"reason": "Lý do X"}, ["Điều 1"])  # type: ignore[arg-type]

    content = client.request["messages"][0]["content"]
    assert "Lý do X" in content and "Điều 1" in content
    assert result.verdict.grounded is False


def test_judge_that_is_cut_off_gives_no_score() -> None:
    with pytest.raises(ClaimError, match="max_tokens"):
        judge(FakeJudge("max_tokens"), "fake", {}, {}, [])  # type: ignore[arg-type]


def test_judge_gets_the_policy_figures_the_agent_saw(session: Session) -> None:
    add_policy(session)

    result = with_policy(session, {"policy_id": "P-TEST", "admission_date": "2025-01-11"})

    assert result["hop_dong"]["effective_date"] == "2025-01-01"
    assert result["hop_dong"]["days_from_effective_to_admission"] == 10
    assert result["hop_dong"]["annual_limit_vnd"] == 50_000_000
