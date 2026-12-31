"""Chạy agent trên các tình huống có đáp án (samples/agent_cases.json) rồi chấm bằng CODE."""

# KHÁI NIỆM: chạy trong transaction rồi rollback
# - Là gì: mở một transaction bọc ngoài; commit() bên trong chỉ tạo savepoint, cuối cùng hủy hết.
# - Mạnh: chạy đúng code thật mà database dev không đầy hồ sơ thử. Yếu: xong là không còn gì trong
#   database để xem lại, nên kết quả phải ghi ra file.
# - Khi nào dùng: chạy thử code có ghi dữ liệu trên dữ liệu tạm.
# - Vì sao ở đây: vài chục lần chạy sẽ làm rác màn hình duyệt. Cách khác: một database riêng.
#
# KHÁI NIỆM: chạy lặp lại trong eval
# - Model không cho kết quả giống nhau mỗi lần. Một lần đúng không biết là chắc hay may, nên mỗi
#   tình huống chạy nhiều lần và đếm cả số tình huống đúng ở MỌI lần.
#
# KHÁI NIỆM: eval hồi quy có ngưỡng (gate)
# - Là gì: chạy một bộ tình huống nhỏ sau khi sửa prompt hay đổi model; kém hơn ngưỡng thì báo hỏng.
#   Giống ngưỡng coverage của Jest, nhưng đo chất lượng câu trả lời.
# - Mạnh: bắt được prompt hỏng mà test thường (client giả) không thấy. Yếu: tốn tiền, và model dao
#   động nên có lúc báo nhầm; chỉ bắt được lỗi LỚN.
# - Khi nào dùng: trước khi gộp thay đổi về prompt, model hoặc tool.
# - Vì sao ở đây: đã có số đo để đặt ngưỡng. Cách khác: so từng lần với lần trước, nhưng hai lượt
#   giống hệt nhau cũng lệch nhau một hai lần chạy.

import json
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

import httpx
from anthropic import Anthropic, APIError
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Engine, delete
from sqlmodel import Session, col, select

from claimlens.agent import SYSTEM_PROMPT, Assessment, assess_claim
from claimlens.config import Settings
from claimlens.embeddings import Embedder, Embeddings, InputType
from claimlens.errors import ClaimError
from claimlens.models import AuditLog, Claim, ClaimStatus, LineItem, ModelCall
from claimlens.pricing import cost_usd
from claimlens.rules import check_claim
from claimlens.schemas import ClaimData
from claimlens.tools import get_claim
from claimlens.usage import short_hash

CRITERIA = ("recommendation", "payout", "excluded", "articles", "notes")

# Bộ nhỏ cho gate, có đủ ba loại đề xuất. Hai lượt đo ngày 31/12/2026 đều đạt 14/15.
GATE_CASES = ("hoso_01", "hoso_02", "hoso_05", "hoso_07", "bien_chung_thai_san")
GATE_RUNS = 3
# Cho sai 3 trên 15 lần (đạt ít nhất 12). Nếu tỷ lệ đạt thật là 14/15 thì báo nhầm khoảng 1-2%.
GATE_MAX_FAILED = 3


class Expected(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recommendation: Literal["approve", "reject", "needs_more_info"]
    payout_vnd: int | None  # None: không chấm
    excluded: list[int] | None  # vị trí dòng (từ 0) phải bị loại; None: không chấm
    articles: list[int]  # các Điều bắt buộc phải trích; [] là không chấm
    # Vị trí (từ 0) các ghi chú phải nêu làm nguồn, đúng và đủ; [] là không được nêu ghi chú nào.
    notes: list[int] | None = None  # None: không chấm


class CaseNote(BaseModel):
    """Ghi chú người duyệt đã viết ở một hồ sơ trước của cùng bệnh viện."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    note: str


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    policy_id: str
    sample: str | None = None  # file đáp án trích xuất trong samples/
    claim: ClaimData | None = None  # hoặc dữ liệu viết thẳng trong file tình huống
    expect: Expected
    note: str = ""  # lời giải thích cho người đọc file, agent không thấy
    past_notes: list[CaseNote] = []  # trí nhớ có sẵn khi agent chạy


class Run(BaseModel):
    """Một lần chạy một tình huống; lưu ra file để chấm lại và để judge đọc."""

    case_id: str
    number: int
    claim: dict[str, Any]  # đúng dạng model đã thấy (tên đã che)
    assessment: Assessment | None
    error: str | None
    seconds: float  # gồm cả lúc đợi hạn mức của Voyage
    claude_seconds: float = 0.0  # chỉ thời gian chờ Claude; 0 ở các file kết quả cũ
    grades: dict[str, bool | None]


def load_cases(samples: Path, file: str = "agent_cases.json") -> list[Case]:
    raw = json.loads((samples / file).read_text(encoding="utf-8"))
    return [Case.model_validate(item) for item in raw]


def build_claim(case: Case, samples: Path) -> Claim:
    """Dựng hồ sơ thẳng từ đáp án, để đo riêng agent và không tốn tiền trích xuất."""
    data = case.claim
    if data is None:
        if case.sample is None:
            raise ValueError(f"{case.id}: cần sample hoặc claim")
        data = ClaimData.model_validate_json((samples / case.sample).read_text(encoding="utf-8"))
    claim = Claim(
        policy_id=case.policy_id,
        status=ClaimStatus.NEEDS_REVIEW,
        file_path="eval",
        media_type="application/pdf",
        **data.model_dump(exclude={"line_items"}),
    )
    claim.line_items = [LineItem(**item.model_dump()) for item in data.line_items]
    claim.warnings = check_claim(claim)
    return claim


def add_past_notes(session: Session, case: Case, hospital: str | None) -> list[int]:
    """Tạo các hồ sơ cũ đã quyết định kèm ghi chú; trả về số của chúng theo đúng thứ tự."""
    ids = []
    for past in case.past_notes:
        old = Claim(
            hospital=hospital,
            status=ClaimStatus(past.decision),
            file_path="eval",
            media_type="application/pdf",
        )
        session.add(old)
        session.flush()  # để có id
        assert old.id is not None
        changes = {"status": ["needs_review", past.decision], "note": [None, past.note]}
        session.add(AuditLog(claim_id=old.id, action="decision", actor="eval", changes=changes))
        ids.append(old.id)
    return ids


@contextmanager
def rolled_back_session(engine: Engine) -> Iterator[Session]:
    """Session mà mọi thay đổi, kể cả đã commit(), đều bị hủy khi ra khỏi khối with.

    Bên trong không thấy ghi chú có sẵn trong database, để máy nào chạy eval cũng ra như nhau. Lệnh
    xóa nằm ở đây, sát rollback, để không ai gọi nhầm nó trên dữ liệu thật.
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                session.execute(delete(AuditLog).where(col(AuditLog.action) == "decision"))
                yield session
        finally:
            transaction.rollback()


class CachedEmbedder:
    """Nhớ vector của câu đã embed và đợi rồi thử lại khi bị 429, cho gói Voyage miễn phí."""

    def __init__(
        self, inner: Embedder, wait: Callable[[float], None] = time.sleep, attempts: int = 5
    ) -> None:
        self.inner = inner
        self.model = inner.model
        self.wait = wait
        self.attempts = attempts
        self.cache: dict[tuple[str, str], list[float]] = {}

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings:
        missing = [t for t in dict.fromkeys(texts) if (input_type, t) not in self.cache]
        tokens = 0
        if missing:
            result = self.call(missing, input_type)
            tokens = result.tokens
            for text, vector in zip(missing, result.vectors, strict=True):
                self.cache[(input_type, text)] = vector
        return Embeddings([self.cache[(input_type, t)] for t in texts], tokens)

    def call(self, texts: list[str], input_type: InputType) -> Embeddings:
        for _ in range(self.attempts - 1):
            try:
                return self.inner.embed(texts, input_type)
            except httpx.HTTPStatusError as error:
                if error.response.status_code != 429:
                    raise
                self.wait(30)
        return self.inner.embed(texts, input_type)  # lần cuối: lỗi thì để lỗi bay ra


def run_case(
    session: Session,
    client: Anthropic,
    embedder: Embedder,
    settings: Settings,
    case: Case,
    samples: Path,
    number: int,
    system_prompt: str = SYSTEM_PROMPT,
) -> Run:
    claim = build_claim(case, samples)
    session.add(claim)
    note_ids = add_past_notes(session, case, claim.hospital)
    session.commit()
    assert claim.id is not None
    snapshot = get_claim(session, claim.id)
    assessment, error = None, None
    start = time.perf_counter()
    try:
        assessment = assess_claim(
            session, client, embedder, settings, claim.id, system_prompt=system_prompt
        )
    except (ClaimError, APIError, httpx.HTTPError) as problem:
        error = type(problem).__name__  # chỉ ghi loại lỗi
    return Run(
        case_id=case.id,
        number=number,
        claim=snapshot,
        assessment=assessment,
        error=error,
        seconds=time.perf_counter() - start,
        claude_seconds=claude_seconds(session, claim.id),
        grades=grade(case.expect, snapshot, assessment, note_ids),
    )


def claude_seconds(session: Session, claim_id: int) -> float:
    """Cộng thời gian các bước agent từ bảng model_call, để không lẫn thời gian đợi Voyage."""
    calls = session.exec(
        select(ModelCall).where(ModelCall.claim_id == claim_id, ModelCall.purpose == "agent")
    )
    return sum(call.duration_ms for call in calls) / 1000


def grade(
    expect: Expected,
    claim: dict[str, Any],
    assessment: Assessment | None,
    note_ids: list[int],  # số hồ sơ thật của các ghi chú, database sinh ra lúc chạy
) -> dict[str, bool | None]:
    """True/False cho từng tiêu chí; None là không chấm. Không ra đề xuất thì tính là SAI."""
    graded = {
        "recommendation": True,
        "payout": expect.payout_vnd is not None,
        "excluded": expect.excluded is not None,
        "articles": bool(expect.articles),
        "notes": expect.notes is not None,
    }
    if assessment is None:
        return {name: False if wanted else None for name, wanted in graded.items()}

    # Counter: đếm cả số lần, vì hai dòng có thể trùng tên và số tiền.
    wanted_lines = Counter(
        (claim["line_items"][i]["description"], claim["line_items"][i]["amount_vnd"])
        for i in expect.excluded or []
    )
    actual_lines = Counter((item.description, item.amount_vnd) for item in assessment.excluded)
    cited = {clause.article for clause in assessment.clauses}
    correct = {
        "recommendation": assessment.recommendation == expect.recommendation,
        "payout": assessment.payout_vnd == expect.payout_vnd,
        "excluded": actual_lines == wanted_lines,
        "articles": set(expect.articles) <= cited,  # "<=": là tập con
        "notes": set(assessment.note_claim_ids) == {note_ids[i] for i in expect.notes or []},
    }
    return {name: correct[name] if graded[name] else None for name in CRITERIA}


def passed(run: Run) -> bool:
    return all(value is not False for value in run.grades.values())


def gate_problems(cases: list[Case], runs: list[Run]) -> list[str]:
    """Các lý do không đạt ngưỡng; [] là đạt.

    Chạy thêm chỉ làm số lần sai tăng, không giảm. Vì vậy gọi được cả khi chưa chạy hết: đã có lý do
    thì chắc chắn không đạt và dừng luôn được.
    """
    expected = {case.id: case.expect.recommendation for case in cases}
    wrong_approvals = [
        run.case_id
        for run in runs
        if run.assessment
        and run.assessment.recommendation == "approve"
        and expected[run.case_id] != "approve"
    ]
    failed = sum(not passed(run) for run in runs)
    errors = sum(run.assessment is None for run in runs)
    # Sai ở MỌI lần là lỗi có hệ thống, không phải dao động. Đếm tổng thì nó chỉ là 3 trên 15.
    always_failed = []
    for case in cases:
        mine = [run for run in runs if run.case_id == case.id]
        # Phải chạy đủ số lần mới kết luận: lần đầu sai chưa nói lên điều gì.
        if len(mine) >= GATE_RUNS and not any(passed(run) for run in mine):
            always_failed.append(case.id)

    problems = []
    if wrong_approvals:  # lỗi nguy hiểm nhất nên không cho phép lần nào
        problems.append(f"đề xuất duyệt sai: {', '.join(wrong_approvals)}")
    if always_failed:
        problems.append(f"sai ở mọi lần: {', '.join(always_failed)}")
    if failed > GATE_MAX_FAILED:
        # Nêu riêng số lần không ra đề xuất: có thể do mạng hay API key, không phải do prompt.
        problems.append(
            f"sai {failed} lần, chỉ cho phép {GATE_MAX_FAILED} ({errors} lần không ra đề xuất)"
        )
    return problems


def run_cost(run: Run) -> float:
    a = run.assessment
    if a is None:
        return 0.0
    cost = cost_usd(
        a.model, a.input_tokens, a.output_tokens, a.cache_write_tokens, a.cache_read_tokens
    )
    return cost or 0.0


def prompt_version(system_prompt: str = SYSTEM_PROMPT) -> str:
    return short_hash(system_prompt)


def report(
    cases: list[Case],
    runs: list[Run],
    settings: Settings,
    date: str,
    system_prompt: str = SYSTEM_PROMPT,
) -> str:
    done = [run for run in runs if run.assessment]
    lines = [
        f"# Eval agent, {date}",
        "",
        # Ngoặc đơn: cho người đọc biết hai chuỗi này cố ý nối làm một phần tử.
        (
            f"Model: `{settings.agent_model}`, effort: `{settings.claude_effort}`, "
            f"prompt: `{prompt_version(system_prompt)}`, {len(cases)} tình huống, {len(runs)} lần chạy"
        ),
        "",
        "| Tiêu chí | Đúng / được chấm |",
        "| --- | --- |",
    ]
    for name in CRITERIA:
        values = [run.grades[name] for run in runs if run.grades[name] is not None]
        lines.append(f"| {name} | {sum(map(bool, values))}/{len(values)} |")

    lines += ["", "| Tình huống | Mong đợi | Các lần trả lời | Đạt |", "| --- | --- | --- | --- |"]
    stable = 0
    for case in cases:
        mine = [run for run in runs if run.case_id == case.id]
        if not mine:
            continue
        answers = ", ".join(
            run.assessment.recommendation if run.assessment else f"lỗi {run.error}" for run in mine
        )
        good = sum(passed(run) for run in mine)
        stable += good == len(mine)
        lines.append(
            f"| {case.id} | {case.expect.recommendation} | {answers} | {good}/{len(mine)} |"
        )

    refused = sum(not step.ok for run in done if run.assessment for step in run.assessment.steps)
    steps = sum(len(run.assessment.steps) for run in done if run.assessment)
    tokens_in = sum(run.assessment.input_tokens for run in done if run.assessment)
    tokens_out = sum(run.assessment.output_tokens for run in done if run.assessment)
    written = sum(run.assessment.cache_write_tokens for run in done if run.assessment)
    read = sum(run.assessment.cache_read_tokens for run in done if run.assessment)
    total_cost = sum(map(run_cost, runs))
    lines += [
        "",
        f"- Tình huống đạt ở MỌI lần: {stable}/{len(cases)}",
        f"- Lần chạy không ra đề xuất: {len(runs) - len(done)}",
        f"- Lời gọi tool: {steps}, bị từ chối: {refused}",
        (
            f"- Token: {tokens_in} vào (không cache), {written} ghi cache, {read} đọc cache, "
            f"{tokens_out} ra"
        ),
        f"- Chi phí Claude: {total_cost:.4f} USD, trung bình {total_cost / len(runs):.4f} mỗi lần",
        (
            f"- Thời gian trung bình: {sum(r.seconds for r in runs) / len(runs):.1f} giây "
            "(gồm cả lúc đợi giới hạn của Voyage), "
            f"riêng chờ Claude {sum(r.claude_seconds for r in runs) / len(runs):.1f} giây"
        ),
    ]
    return "\n".join(lines) + "\n"
