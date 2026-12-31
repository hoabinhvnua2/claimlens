"""Đo chất lượng tìm điều khoản với samples/retrieval.json. Chỉ gọi Voyage.

Chạy trong api/:  uv run python scripts/evaluate_retrieval.py
Không cần database. Gói miễn phí giới hạn số request nên script có thể phải đợi vài lần.
"""

# KHÁI NIỆM: thử lại khi bị 429 (retry)
# - 429 Too Many Requests: gọi quá nhanh. Đợi rồi gọi lại là được.
# - Chỉ thử lại lỗi TẠM THỜI. Sai key (401) mà thử lại thì chỉ tốn thời gian.

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

from claimlens.embeddings import Embedder, Embeddings, InputType, VoyageEmbedder, get_embedder
from claimlens.retrieval_eval import (
    Question,
    QuestionResult,
    body_only,
    by_article,
    evaluate,
    make_chunks,
    mean,
    summary,
    three_articles,
)

ROOT = Path(__file__).parents[2]
SAMPLES = ROOT / "samples"
RESULTS = ROOT / "data" / "eval"

# Mỗi cấu hình chỉ khác cấu hình đầu ĐÚNG MỘT thứ, để biết thay đổi nào gây ra khác biệt.
CONFIGS = [
    ("A. mỗi Điều một đoạn (đang dùng)", "voyage-4-lite", by_article),
    ("B. bỏ tiêu đề", "voyage-4-lite", body_only),
    ("C. 3 Điều một đoạn", "voyage-4-lite", three_articles),
    ("D. model lớn hơn", "voyage-4", by_article),
]


class Patient:
    """Bọc một embedder: gặp 429 thì đợi rồi thử lại. Cùng hình dạng nên dùng thay được."""

    def __init__(self, inner: Embedder) -> None:
        self.inner = inner
        self.model = inner.model

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings:
        for _ in range(8):
            try:
                return self.inner.embed(texts, input_type)
            except httpx.HTTPStatusError as error:
                if error.response.status_code != 429:
                    raise
                print("  bị giới hạn tốc độ, đợi 30 giây...", flush=True)
                time.sleep(30)
        return self.inner.embed(texts, input_type)  # lần cuối: lỗi thì để nổi lên


def report(runs: list[tuple[str, str, list[QuestionResult], int]]) -> str:
    lines = [
        f"# Đo retrieval, {datetime.now():%Y-%m-%d %H:%M}",
        "",
        "| Cấu hình | Model | recall@1 | recall@3 | recall@5 | MRR | Token |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, model, results, tokens in runs:
        numbers = " | ".join(f"{value:.2f}" for value in summary(results).values())
        lines.append(f"| {name} | {model} | {numbers} | {tokens} |")

    name, _, results, _ = runs[0]
    lines += ["", f"## Theo kiểu câu hỏi, cấu hình {name[0]}", ""]
    lines += ["| Kiểu | Số câu | recall@1 | recall@5 | MRR |", "| --- | --- | --- | --- | --- |"]
    answered = [r for r in results if r.question.articles]
    for style in dict.fromkeys(r.question.style for r in answered):
        group = [r for r in answered if r.question.style == style]
        s = summary(group)
        lines.append(
            f"| {style} | {len(group)} | {s['recall@1']:.2f} | {s['recall@5']:.2f} | {s['MRR']:.2f} |"
        )

    lines += [
        "",
        f"## Câu trượt, cấu hình {name[0]} (điều đúng không đứng đầu hoặc thiếu ở top 5)",
        "",
    ]
    for r in answered:
        if r.reciprocal_rank() < 1 or r.recall(5) < 1:
            top = ", ".join(str(min(numbers)) for numbers in r.ranked[:5])
            lines.append(
                f'- {r.question.policy_id} "{r.question.question}": cần Điều '
                f"{r.question.articles}, top 5 là {top}"
            )

    with_answer = [r.top_distance for r in answered]
    without = [r.top_distance for r in results if not r.question.articles]
    lines += [
        "",
        "## Câu không có đáp án",
        "",
        "Tìm kiếm luôn trả về một thứ gì đó. Khoảng cách của kết quả đứng đầu:",
        "",
        "| Loại câu | Thấp nhất | Trung bình | Cao nhất |",
        "| --- | --- | --- | --- |",
        f"| có đáp án | {min(with_answer):.3f} | {mean(with_answer):.3f} | {max(with_answer):.3f} |",
        f"| không có đáp án | {min(without):.3f} | {mean(without):.3f} | {max(without):.3f} |",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    policies = {
        path.stem: path.read_text(encoding="utf-8")
        for path in sorted((SAMPLES / "policies").glob("*.md"))
    }
    data = json.loads((SAMPLES / "retrieval.json").read_text(encoding="utf-8"))
    questions = [Question(**item) for item in data]  # **item: mỗi khóa thành một tham số

    base = get_embedder()
    runs = []
    for name, model, chunker in CONFIGS:
        print(f"Đang đo {name}...", flush=True)
        embedder = Patient(VoyageEmbedder(base.api_key, base.url, model, base.http))
        results, tokens = evaluate(embedder, make_chunks(policies, chunker), questions)
        runs.append((name, model, results, tokens))

    text = report(runs)
    print(text)
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = RESULTS / f"retrieval-{datetime.now():%Y%m%d-%H%M%S}.md"
    saved.write_text(text, encoding="utf-8")
    print(f"Đã lưu: {saved}")


if __name__ == "__main__":
    main()
