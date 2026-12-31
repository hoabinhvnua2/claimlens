"""Các công thức đo tìm kiếm (recall@k, MRR), thử trên số nhỏ có thể tự nhẩm lại."""

import json
from pathlib import Path

from test_retrieval import FakeEmbedder

from claimlens.retrieval import split_articles
from claimlens.retrieval_eval import (
    Question,
    QuestionResult,
    by_article,
    evaluate,
    make_chunks,
    summary,
    three_articles,
)

SAMPLES = Path(__file__).parents[2] / "samples"
POLICIES = {
    name: (SAMPLES / "policies" / f"{name}.md").read_text(encoding="utf-8")
    for name in ("P-001", "P-002")
}
QUESTIONS = [
    Question(**item)
    for item in json.loads((SAMPLES / "retrieval.json").read_text(encoding="utf-8"))
]


# Tạo nhanh một kết quả giả. "*ranked": gom các số còn lại thành tuple, giống ...ranked của JS.
# result([8, 9], 4, 9, 8) nghĩa là cần Điều 8 và 9, máy tìm ra theo thứ tự 4, 9, 8.
def result(wanted: list[int], *ranked: int) -> QuestionResult:
    question = Question("P-001", "thường", wanted, "?")
    return QuestionResult(question, [frozenset({n}) for n in ranked], 0.5)


def test_recall_counts_every_needed_article() -> None:
    r = result([8, 9], 4, 9, 8)

    # Top 1 là {4}: trúng 0/2. Top 2 là {4, 9}: trúng 1/2. Top 3: trúng 2/2.
    assert (r.recall(1), r.recall(2), r.recall(3)) == (0, 0.5, 1)
    assert r.reciprocal_rank() == 0.5


def test_questions_without_an_answer_are_not_scored() -> None:
    assert summary([result([1], 1), result([], 2)])["recall@1"] == 1


def test_bigger_chunks_still_cover_every_article() -> None:
    chunks = make_chunks(POLICIES, three_articles)

    assert len(chunks) == 12
    assert sum(len(c.articles) for c in chunks) == 36


def test_question_file_is_consistent() -> None:
    numbers = {name: {a.number for a in split_articles(text)} for name, text in POLICIES.items()}

    assert len(QUESTIONS) >= 30
    assert {"thường", "đời thường", "không dấu", "không có đáp án"} == {q.style for q in QUESTIONS}
    for q in QUESTIONS:
        # "<=" giữa hai set: là tập con. Phần sau dấu phẩy của assert được in ra khi sai.
        assert set(q.articles) <= numbers[q.policy_id], q.question
        assert (q.articles == []) == (q.style == "không có đáp án"), q.question


def test_evaluate_calls_the_api_twice_and_stays_in_the_policy() -> None:
    results, tokens = evaluate(FakeEmbedder(), make_chunks(POLICIES, by_article), QUESTIONS)

    assert tokens == 36 + len(QUESTIONS)  # bản giả tính mỗi đoạn chữ là 1 token
    for r in results:
        assert len(r.ranked) == (21 if r.question.policy_id == "P-001" else 15)
