# KHÁI NIỆM: eval (đánh giá model)
# - Là gì: chạy model trên một bộ mẫu CÓ ĐÁP ÁN rồi chấm điểm. Giống test, nhưng kết quả là tỉ lệ
#   đúng (7/8) chứ không phải đậu/rớt.
# - Mạnh: đổi prompt hay model thì biết tốt lên hay tệ đi. Yếu: chỉ đúng với bộ mẫu đang có; mỗi
#   lần chạy tốn tiền; kết quả dao động giữa các lần.
# - Khi nào dùng: mọi tính năng dùng LLM, trước khi sửa prompt.
# - Vì sao ở đây: không có số thì không biết hồ sơ được đọc đúng đến đâu. Cách khác: thư viện
#   eval có sẵn (tự viết để hiểu cách chấm, và chấm trường thì vài chục dòng là đủ).
#
# KHÁI NIỆM: Counter
# - Là gì: dict đếm số lần xuất hiện. Phép & giữ phần chung của hai bên, có tính số lượng.
# - Vì sao ở đây: so hai danh sách dòng chi phí mà không phụ thuộc thứ tự; thiếu một dòng thì chỉ
#   mất một điểm chứ không lệch cả bảng.
#
# File này không in ra màn hình và không đọc dòng lệnh (việc đó ở scripts/evaluate.py),
# nhờ vậy test được bằng client giả.

import hashlib
import json
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from anthropic import Anthropic

from claimlens.config import Settings
from claimlens.extraction import SYSTEM_PROMPT, ExtractionResult, extract
from claimlens.rules import find_problems
from claimlens.schemas import ClaimData, ExtractedItem

MEDIA_TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".png": "image/png"}

# USD cho 1 triệu token (vào, ra), tra tháng 12/2026. Giá có thể đổi.
# Giá Haiku ở đây là cho prompt dưới 100.000 token.
PRICES = {
    "claude-opus-5-6": (4.0, 20.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-haiku-5-5": (0.1, 0.5),
}

TEXT_FIELDS = ("patient_name", "hospital", "diagnosis")
EXACT_FIELDS = ("admission_date", "discharge_date", "total_vnd")
FIELDS = (*TEXT_FIELDS, *EXACT_FIELDS, "line_items")


def normalize(text: str | None) -> str | None:
    """Bỏ khác biệt hoa thường, dấu câu và khoảng trắng thừa. Dấu tiếng Việt được GIỮ."""
    if text is None:
        return None
    # NFC: "ệ" có thể được mã hóa một ký tự hoặc ghép nhiều ký tự; đưa về cùng một kiểu.
    text = unicodedata.normalize("NFC", text).casefold()
    # Loại ký tự thuộc nhóm "P" (punctuation).
    text = "".join(" " if unicodedata.category(c).startswith("P") else c for c in text)
    return " ".join(text.split())


def line_keys(items: list[ExtractedItem]) -> Counter[tuple[str | None, int | None]]:
    return Counter((normalize(item.description), item.amount_vnd) for item in items)


@dataclass
class FileScore:
    file: str
    correct: dict[str, bool]  # trường -> đúng hay sai
    wrong: dict[str, tuple[str, str]]  # trường sai -> (đáp án, model đọc được)
    lines_expected: int
    lines_found: int  # số dòng đúng cả tên và tiền
    lines_extra: int  # số dòng model trả ra mà đáp án không có (hoặc sai)
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    model: str = ""
    error: str | None = None
    warnings_ok: bool = False  # cảnh báo cuối cùng có đúng như mong đợi không


def score(file: str, expected: ClaimData, actual: ClaimData) -> FileScore:
    correct: dict[str, bool] = {}
    wrong: dict[str, tuple[str, str]] = {}
    for field in (*TEXT_FIELDS, *EXACT_FIELDS):
        want, got = getattr(expected, field), getattr(actual, field)
        if field in TEXT_FIELDS:
            correct[field] = normalize(want) == normalize(got)
        else:
            correct[field] = want == got  # tiền và ngày phải khớp tuyệt đối
        if not correct[field]:
            # Không ghi tên người bệnh vào báo cáo, kể cả tên giả.
            private = field == "patient_name"
            wrong[field] = ("(ẩn)", "(ẩn)") if private else (str(want), str(got))

    want_lines, got_lines = line_keys(expected.line_items), line_keys(actual.line_items)
    found = (want_lines & got_lines).total()
    result = FileScore(
        file=file,
        correct=correct,
        wrong=wrong,
        lines_expected=want_lines.total(),
        lines_found=found,
        lines_extra=got_lines.total() - found,
    )
    correct["line_items"] = found == result.lines_expected and result.lines_extra == 0
    if not correct["line_items"]:
        summary = f"đúng {found}/{result.lines_expected}, thừa {result.lines_extra}"
        wrong["line_items"] = (f"{result.lines_expected} dòng", summary)
    return result


def failed(file: str, expected: ClaimData, error: str) -> FileScore:
    """File không đọc được tính là SAI mọi trường, không được bỏ khỏi mẫu số."""
    return FileScore(
        file=file,
        correct=dict.fromkeys(FIELDS, False),
        wrong={},
        lines_expected=len(expected.line_items),
        lines_found=0,
        lines_extra=0,
        error=error,
    )


def run_eval(
    client: Anthropic,
    settings: Settings,
    samples: Path,
    only: list[str] | None = None,
    group: str | None = None,
) -> list[FileScore]:
    """Đọc từng file trong manifest.json bằng Claude rồi chấm. Mỗi file là một lần gọi."""
    manifest = json.loads((samples / "manifest.json").read_text(encoding="utf-8"))
    scores = []
    for entry in manifest:
        name = entry["file"]
        if (only and name not in only) or (group and entry["group"] != group):
            continue
        answer = (samples / entry["expected"]).read_text(encoding="utf-8")
        expected = ClaimData.model_validate_json(answer)
        path = samples / name
        start = time.perf_counter()
        try:
            result: ExtractionResult = extract(
                client, path.read_bytes(), MEDIA_TYPES[path.suffix], settings
            )
        except Exception as error:  # noqa: BLE001 - một file hỏng không được dừng cả lượt đo
            scores.append(failed(name, expected, type(error).__name__))
            continue
        item = score(name, expected, result.data)
        codes = [problem.code for problem in find_problems(result.data)]
        item.warnings_ok = sorted(codes) == sorted(entry["expected_warnings"])
        item.seconds = time.perf_counter() - start
        item.model = result.model
        item.input_tokens = result.input_tokens
        item.output_tokens = result.output_tokens
        scores.append(item)
    return scores


def cost_usd(item: FileScore) -> float | None:
    """None nếu không biết giá của model đã trả lời (ví dụ model dự phòng)."""
    if item.model not in PRICES:
        return None
    price_in, price_out = PRICES[item.model]
    return (item.input_tokens * price_in + item.output_tokens * price_out) / 1_000_000


def prompt_version() -> str:
    """Mã ngắn đổi theo prompt và schema, để biết hai lần đo có dùng cùng prompt không."""
    text = SYSTEM_PROMPT + json.dumps(ClaimData.model_json_schema(), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def report(scores: list[FileScore], settings: Settings, date: str, group: str | None = None) -> str:
    """Bảng Markdown: độ đúng từng trường, chi phí, và những chỗ sai."""
    total = len(scores)
    lines = [
        f"# Eval trích xuất, {date}",
        "",
        # Ngoặc đơn: cho người đọc biết hai chuỗi này cố ý nối làm một phần tử.
        (
            f"Model: `{settings.claude_model}`, effort: `{settings.claude_effort}`, "
            f"prompt: `{prompt_version()}`, bộ: {group or 'tất cả'}, số hồ sơ: {total}"
        ),
        "",
        "| Trường | Đúng |",
        "| --- | --- |",
    ]
    lines += [f"| {field} | {sum(s.correct[field] for s in scores)}/{total} |" for field in FIELDS]
    found = sum(s.lines_found for s in scores)
    expected = sum(s.lines_expected for s in scores)
    costs = [cost for s in scores if (cost := cost_usd(s)) is not None]
    lines += [
        "",
        f"- Hồ sơ ra đúng cảnh báo: {sum(s.warnings_ok for s in scores)}/{total}",
        f"- Dòng chi phí đúng: {found}/{expected}, thừa {sum(s.lines_extra for s in scores)}",
        (
            f"- Token: {sum(s.input_tokens for s in scores)} vào, "
            f"{sum(s.output_tokens for s in scores)} ra"
        ),
    ]
    if costs:
        lines.append(
            f"- Chi phí ước tính: {sum(costs):.4f} USD cho {len(costs)} hồ sơ, "
            f"trung bình {sum(costs) / len(costs):.4f} USD mỗi hồ sơ"
        )
        seconds = [s.seconds for s in scores if s.error is None]
        lines.append(f"- Thời gian trung bình: {sum(seconds) / len(seconds):.1f} giây")

    lines += ["", "## Chỗ sai", ""]
    problems = [f"- {s.file}: không đọc được ({s.error})" for s in scores if s.error]
    problems += [
        f"- {s.file}, `{field}`: đáp án `{want}`, model `{got}`"
        for s in scores
        for field, (want, got) in s.wrong.items()
    ]
    lines += problems or ["Không có."]
    return "\n".join(lines) + "\n"
