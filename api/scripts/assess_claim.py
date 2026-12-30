"""Chạy agent thật cho một hồ sơ và in từng message. TỐN TIỀN, nên phải có --yes.

Chạy trong api/:  uv run python scripts/assess_claim.py 1 --yes
Đề xuất được ghi vào audit log của database đang dùng.
"""

import argparse
import json
import sys
import time
from typing import Any

from anthropic.types.beta import BetaMessageParam
from sqlmodel import Session

from claimlens.agent import assess_claim
from claimlens.ai import get_ai
from claimlens.config import get_settings
from claimlens.db import engine
from claimlens.embeddings import get_embedder
from claimlens.errors import ClaimError
from claimlens.evaluation import PRICES


def show(message: BetaMessageParam) -> None:
    content = message["content"]
    print(f"----- {message['role']} -----")
    if isinstance(content, str):
        print(content)
        return
    for block in content:
        # Khối do model trả về là object Pydantic, khối ta tự tạo là dict.
        data: dict[str, Any] = (
            dict(block) if isinstance(block, dict) else block.model_dump(exclude_none=True)
        )
        data.pop("signature", None)  # chuỗi mã hóa dài của khối suy nghĩ, không đọc được
        print(json.dumps(data, ensure_ascii=False))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description="Chạy agent cho một hồ sơ")
    parser.add_argument("claim_id", type=int)
    parser.add_argument("--yes", action="store_true", help="đồng ý gọi Claude thật (tốn tiền)")
    args = parser.parse_args()

    settings = get_settings()
    if not args.yes:
        print(f"Sẽ gọi {settings.agent_model} cho hồ sơ {args.claim_id}. Thêm --yes để chạy thật.")
        return

    start = time.perf_counter()
    with Session(engine) as session:
        try:
            result = assess_claim(
                session, get_ai(), get_embedder(), settings, args.claim_id, trace=show
            )
        except ClaimError as error:
            print(f"Lỗi: {error}")
            return
    print("===== Đề xuất =====")
    print(result.model_dump_json(indent=2, exclude={"steps"}))
    print(f"thời gian: {time.perf_counter() - start:.1f} giây, {len(result.steps)} lời gọi tool")
    if result.model in PRICES:
        price_in, price_out = PRICES[result.model]
        cost = (result.input_tokens * price_in + result.output_tokens * price_out) / 1_000_000
        print(f"chi phí ước tính: {cost:.4f} USD")


if __name__ == "__main__":
    main()
