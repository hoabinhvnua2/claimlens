# KHÁI NIỆM: recall@k và MRR
# - recall@k: trong các điều ĐÚNG của một câu hỏi, bao nhiêu phần nằm trong k kết quả đầu.
#   Ví dụ cần Điều 8 và 9, top 5 chỉ có Điều 9 thì recall@5 = 0,5.
# - MRR (Mean Reciprocal Rank): 1 / vị trí của điều đúng ĐẦU TIÊN, rồi lấy trung bình.
#   Đứng đầu được 1, đứng thứ hai được 0,5, thứ tư được 0,25.
# - recall@k hỏi "model có ĐỦ thông tin không"; MRR hỏi "điều đúng có đứng cao không".
# - Yếu: chỉ đo khâu TÌM. Tìm đúng mà LLM đọc sai thì hai số này không thấy.
# - Vì sao ở đây: tìm sót điều loại trừ thì agent đề xuất sai, dù model đọc giỏi đến đâu.
#
# Xếp hạng ở đây làm bằng Python (quét hết, chính xác như pgvector khi chưa có index), nên thử
# được nhiều cách cắt đoạn và nhiều model mà không phải ghi vào database.

from collections.abc import Callable
from dataclasses import dataclass

from claimlens.embeddings import Embedder
from claimlens.retrieval import Article, split_articles


@dataclass
class Chunk:
    policy_id: str
    articles: frozenset[int]  # đoạn này chứa những Điều nào (frozenset: tập hợp không sửa được)
    content: str


# Một "chunker" là hàm: nhận các Điều của một hợp đồng, trả về (tập số điều, nội dung đoạn).
Chunker = Callable[[list[Article]], list[tuple[frozenset[int], str]]]


def by_article(articles: list[Article]) -> list[tuple[frozenset[int], str]]:
    """Cách đang dùng trong database: mỗi Điều một đoạn, có số và tiêu đề."""
    return [(frozenset({a.number}), a.content) for a in articles]


def body_only(articles: list[Article]) -> list[tuple[frozenset[int], str]]:
    """Bỏ dòng "Điều N. Tiêu đề": thử xem tiêu đề giúp được bao nhiêu."""
    return [(frozenset({a.number}), a.content.split("\n", 1)[1]) for a in articles]


def three_articles(articles: list[Article]) -> list[tuple[frozenset[int], str]]:
    """Đoạn to gấp ba."""
    groups = [articles[i : i + 3] for i in range(0, len(articles), 3)]
    return [
        (frozenset(a.number for a in group), "\n\n".join(a.content for a in group))
        for group in groups
    ]


def make_chunks(policies: dict[str, str], chunker: Chunker) -> list[Chunk]:
    return [
        Chunk(policy_id, numbers, content)
        for policy_id, text in policies.items()
        for numbers, content in chunker(split_articles(text))
    ]


@dataclass
class Question:
    policy_id: str
    style: str
    articles: list[int]  # đáp án; rỗng nghĩa là hợp đồng không nói tới
    question: str


@dataclass
class QuestionResult:
    question: Question
    ranked: list[frozenset[int]]  # các đoạn, gần nhất đứng đầu
    top_distance: float

    def recall(self, k: int) -> float:
        found = frozenset().union(*self.ranked[:k])
        return len(found & set(self.question.articles)) / len(self.question.articles)

    def reciprocal_rank(self) -> float:
        for rank, numbers in enumerate(self.ranked, 1):
            if numbers & set(self.question.articles):
                return 1 / rank
        return 0.0


def evaluate(
    embedder: Embedder, chunks: list[Chunk], questions: list[Question]
) -> tuple[list[QuestionResult], int]:
    """Trả về kết quả từng câu và số token. Chỉ gọi API HAI lần (gộp cả lô)."""
    documents = embedder.embed([c.content for c in chunks], "document")
    queries = embedder.embed([q.question for q in questions], "query")
    results = []
    for question, query in zip(questions, queries.vectors, strict=True):
        scored = [
            (1 - sum(x * y for x, y in zip(query, vector, strict=True)), chunk)
            for chunk, vector in zip(chunks, documents.vectors, strict=True)
            if chunk.policy_id == question.policy_id  # luôn lọc theo hợp đồng
        ]
        scored.sort(key=lambda pair: pair[0])
        results.append(QuestionResult(question, [c.articles for _, c in scored], scored[0][0]))
    return results, documents.tokens + queries.tokens


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def summary(results: list[QuestionResult]) -> dict[str, float]:
    """Chỉ tính trên câu CÓ đáp án."""
    answered = [r for r in results if r.question.articles]
    return {
        "recall@1": mean([r.recall(1) for r in answered]),
        "recall@3": mean([r.recall(3) for r in answered]),
        "recall@5": mean([r.recall(5) for r in answered]),
        "MRR": mean([r.reciprocal_rank() for r in answered]),
    }
