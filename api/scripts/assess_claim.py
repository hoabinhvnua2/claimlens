"""Chạy agent thật cho một hồ sơ và in từng message. TỐN TIỀN, nên phải có --yes.

Chạy trong api/:  uv run python scripts/assess_claim.py 1 --yes
Đề xuất được ghi vào audit log của database đang dùng.
--full-policy: đưa toàn bộ điều khoản vào prompt thay cho search_policy, để đo so sánh. Đề xuất mới
nhất là cái hiện trên màn hình, nên chạy cách này TRƯỚC rồi mới chạy cách thường.
"""

import argparse
import json
import sys
import time
from typing import Any

import httpx
from anthropic.types.beta import BetaMessageParam
from sqlmodel import Session

from claimlens.agent import assess_claim
from claimlens.ai import get_ai
from claimlens.config import get_settings
from claimlens.db import engine
from claimlens.embeddings import get_embedder
from claimlens.errors import ClaimError
from claimlens.pricing import cost_usd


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
    parser.add_argument("--full-policy", action="store_true", help="không dùng RAG")
    args = parser.parse_args()

    settings = get_settings()
    if not args.yes:
        print(f"Sẽ gọi {settings.agent_model} cho hồ sơ {args.claim_id}. Thêm --yes để chạy thật.")
        return

    start = time.perf_counter()
    with Session(engine) as session:
        try:
            result = assess_claim(
                session,
                get_ai(),
                get_embedder(),
                settings,
                args.claim_id,
                trace=show,
                full_policy=args.full_policy,
            )
        except ClaimError as error:
            print(f"Lỗi: {error}")
            return
        except httpx.HTTPError as error:  # Voyage: mất mạng hoặc 429 (đợi một phút rồi chạy lại)
            print(f"Lỗi tìm điều khoản: {type(error).__name__}")
            return
    print("===== Đề xuất =====")
    print(f"cách: {'toàn bộ điều khoản' if args.full_policy else 'RAG'}")
    print(result.model_dump_json(indent=2, exclude={"steps"}))
    print(f"thời gian: {time.perf_counter() - start:.1f} giây, {len(result.steps)} lời gọi tool")
    cost = cost_usd(
        result.model,
        result.input_tokens,
        result.output_tokens,
        result.cache_write_tokens,
        result.cache_read_tokens,
    )
    if cost is not None:
        print(f"chi phí ước tính: {cost:.4f} USD")


if __name__ == "__main__":
    main()
