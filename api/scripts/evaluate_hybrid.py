"""So năm cách tìm trên samples/retrieval.json (bài 18).

Chạy trong api/:  uv run python scripts/evaluate_hybrid.py
Cần PostgreSQL đang chạy và VOYAGE_API_KEY. Không ghi gì vào database.
Rerank là một request cho mỗi câu hỏi, gói miễn phí giới hạn số request nên chạy khá lâu.
"""

import json
import sys
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import httpx
from evaluate_retrieval import Patient  # cùng thư mục scripts/
from sqlalchemy import text
from sqlmodel import Session

from claimlens.config import get_settings
from claimlens.db import engine
from claimlens.embeddings import get_embedder
from claimlens.hybrid import keyword_rank, reciprocal_rank_fusion
from claimlens.rerank import VoyageReranker
from claimlens.retrieval_eval import (
    Question,
    QuestionResult,
    by_article,
    evaluate,
    make_chunks,
    mean,
    summary,
)

ROOT = Path(__file__).parents[2]
SAMPLES = ROOT / "samples"
RESULTS = ROOT / "data" / "eval"

# Số đoạn đưa vào rerank. Hợp đồng chỉ có 15 đến 21 điều, nên lấy 20 là rerank gần hết.
CANDIDATES = 10


def patient[T](call: Callable[[], T]) -> tuple[T, float]:
    """Gọi, gặp 429 thì đợi rồi thử lại. Trả về (kết quả, số giây của lần gọi thành công)."""
    # [T] nghĩa là hàm generic, giống <T> của TypeScript.
    for _ in range(20):
        started = time.perf_counter()
        try:
            return call(), time.perf_counter() - started
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 429:
                raise
            time.sleep(25)
    raise RuntimeError("Bị giới hạn tốc độ quá lâu")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    settings = get_settings()
    embedder = get_embedder()
    reranker = VoyageReranker(
        embedder.api_key, settings.voyage_rerank_url, settings.voyage_rerank_model, embedder.http
    )
    policies = {
        path.stem: path.read_text(encoding="utf-8")
        for path in sorted((SAMPLES / "policies").glob("*.md"))
    }
    data = json.loads((SAMPLES / "retrieval.json").read_text(encoding="utf-8"))
    questions = [Question(**item) for item in data]
    chunks = make_chunks(policies, by_article)

    print("Đang embed...", flush=True)
    vector_results, embed_tokens = evaluate(Patient(embedder), chunks, questions)

    names = ["vector", "từ khóa", "hybrid", "vector + rerank", "hybrid + rerank"]
    rankings: dict[str, list[list[int]]] = {name: [] for name in names}  # theo vị trí đoạn
    contents_of: list[list[str]] = []
    numbers_of: list[list[frozenset[int]]] = []

    with Session(engine) as session:
        # Chỉ bật extension trong transaction này; cuối cùng rollback nên database không đổi.
        session.connection().execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))
        for question, result in zip(questions, vector_results, strict=True):
            own = [c for c in chunks if c.policy_id == question.policy_id]
            contents = [c.content for c in own]
            position = {c.articles: i for i, c in enumerate(own)}
            vector = [position[numbers] for numbers in result.ranked]
            keyword = keyword_rank(session, question.question, contents)
            rankings["vector"].append(vector)
            rankings["từ khóa"].append(keyword)
            rankings["hybrid"].append(reciprocal_rank_fusion([vector, keyword]))
            contents_of.append(contents)
            numbers_of.append([c.articles for c in own])
        session.rollback()

    rerank_tokens = {"vector": 0, "hybrid": 0}
    seconds: list[float] = []
    for i, question in enumerate(questions):
        print(f"Đang rerank câu {i + 1}/{len(questions)}...", flush=True)
        for source in ("vector", "hybrid"):
            candidates = rankings[source][i][:CANDIDATES]
            documents = [contents_of[i][p] for p in candidates]
            (order, tokens), took = patient(
                lambda: reranker.rerank(question.question, documents)  # noqa: B023 - gọi ngay
            )
            rankings[f"{source} + rerank"].append([candidates[j] for j in order])
            rerank_tokens[source] += tokens
            seconds.append(took)

    results = {
        name: [
            QuestionResult(q, [numbers_of[i][p] for p in rankings[name][i]], 0.0)
            for i, q in enumerate(questions)
        ]
        for name in names
    }
    styles = ["thường", "đời thường", "không dấu"]
    lines = [
        f"# So cách tìm, {datetime.now():%Y-%m-%d %H:%M}",
        "",
        "| Cách tìm | recall@1 | recall@3 | recall@5 | MRR | "
        + " | ".join(f"recall@5 {s}" for s in styles)
        + " |",
        "| --- " * (5 + len(styles)) + "|",
    ]
    for name, rows in results.items():
        values = [f"{v:.2f}" for v in summary(rows).values()]
        for style in styles:
            group = [r for r in rows if r.question.style == style]
            values.append(f"{mean([r.recall(5) for r in group]):.2f}")
        lines.append(f"| {name} | " + " | ".join(values) + " |")
    lines += [
        "",
        f"- Embed: {embed_tokens} token ({embedder.model}), tính cả câu hỏi.",
        (
            f"- Rerank ({reranker.model}, {CANDIDATES} đoạn mỗi câu): vector "
            f"{rerank_tokens['vector']} token, hybrid {rerank_tokens['hybrid']} token "
            f"cho {len(questions)} câu."
        ),
        f"- Một lần rerank mất trung bình {mean(seconds):.2f} giây (không tính thời gian đợi 429).",
    ]
    report = "\n".join(lines) + "\n"
    print(report)
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = RESULTS / f"hybrid-{datetime.now():%Y%m%d-%H%M%S}.md"
    saved.write_text(report, encoding="utf-8")
    print(f"Đã lưu: {saved}")


if __name__ == "__main__":
    main()
