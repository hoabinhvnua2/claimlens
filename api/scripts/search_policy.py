"""Thử tìm điều khoản theo nghĩa.

Chạy trong api/:  uv run python scripts/search_policy.py P-002 "sinh mổ có được trả không"
"""

import argparse
import sys

from sqlmodel import Session

from claimlens.db import engine
from claimlens.embeddings import get_embedder
from claimlens.retrieval import search_policy


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description="Tìm điều khoản theo nghĩa")
    parser.add_argument("policy_id")
    parser.add_argument("query")
    parser.add_argument("-k", type=int, default=5, help="số đoạn muốn lấy")
    args = parser.parse_args()

    with Session(engine) as session:
        hits = search_policy(session, get_embedder(), args.policy_id, args.query, args.k)
    if not hits:
        print("Không có đoạn nào. Đã chạy index_policies.py chưa?")
    for rank, hit in enumerate(hits, 1):
        print(f"{rank}. [{hit.distance:.3f}] Điều {hit.article}. {hit.title}")


if __name__ == "__main__":
    main()
