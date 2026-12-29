"""Đưa điều khoản trong samples/policies/ vào database. Chạy lại không bị trùng.

Chạy trong api/:  uv run python scripts/index_policies.py
Cần VOYAGE_API_KEY, database đang chạy, đã migrate và seed hợp đồng.
"""

import sys
from pathlib import Path

from sqlmodel import Session

from claimlens.db import engine
from claimlens.embeddings import get_embedder
from claimlens.models import Policy
from claimlens.retrieval import index_policy

POLICIES = Path(__file__).parents[2] / "samples" / "policies"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    embedder = get_embedder()
    total = 0
    with Session(engine) as session:
        for path in sorted(POLICIES.glob("*.md")):
            policy_id = path.stem  # "P-001.md" -> "P-001"
            if session.get(Policy, policy_id) is None:
                print(f"Bỏ qua {policy_id}: chưa có trong bảng policy (chạy seed_policies.py)")
                continue
            tokens = index_policy(session, embedder, policy_id, path.read_text(encoding="utf-8"))
            total += tokens
            print(f"{policy_id}: đã index, {tokens} token")
    print(f"Tổng: {total} token ({embedder.model})")


if __name__ == "__main__":
    main()
