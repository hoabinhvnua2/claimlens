"""Thí nghiệm bước 2 của bài 16: câu nào "gần" câu nào? Không đụng database.

Chạy trong api/:  uv run python scripts/try_embeddings.py
"""

# KHÁI NIỆM: độ tương đồng = tích vô hướng (dot product)
# - Nhân từng cặp số của hai vector rồi cộng lại. Vector của Voyage có độ dài 1, nên kết quả
#   chính là cosine similarity: càng gần 1 càng giống nghĩa. (distance = 1 - similarity.)

import sys

from claimlens.embeddings import get_embedder

SENTENCES = [
    "Sinh mổ có được trả không?",
    "Không chi trả phẫu thuật lấy thai.",
    "Được chi trả phẫu thuật lấy thai.",
    "Chi phí điều trị biến chứng thai sản được chi trả.",
    "Không chi trả tiền ăn uống.",
    "Bữa cơm trong viện ai trả?",
    "Không chi trả khám và điều trị răng.",
    "Nhổ răng khôn có được bồi thường không?",
    "Hồ sơ phải nộp trong 6 tháng.",
    "Hôm nay trời đẹp.",
]


def similarity(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    result = get_embedder().embed(SENTENCES, "document")
    for i, sentence in enumerate(SENTENCES):
        # Với mỗi câu, in 2 câu gần nó nhất (bỏ chính nó).
        scores = [
            (similarity(result.vectors[i], vector), SENTENCES[j])
            for j, vector in enumerate(result.vectors)
            if j != i
        ]
        print(f"\n{sentence}")
        for score, other in sorted(scores, reverse=True)[:2]:
            print(f"   {score:.3f}  {other}")
    print(f"\n{result.tokens} token")


if __name__ == "__main__":
    main()
