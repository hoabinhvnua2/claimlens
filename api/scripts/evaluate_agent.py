"""Chấm agent trên samples/agent_cases.json. MỖI LẦN CHẠY TỐN TIỀN.

Chạy trong api/ (cần database đã migrate, seed và index điều khoản):
  uv run python scripts/evaluate_agent.py                     # chỉ cho biết sẽ chạy gì
  uv run python scripts/evaluate_agent.py --yes               # 20 tình huống, mỗi cái 3 lần
  uv run python scripts/evaluate_agent.py --yes --runs 1 hoso_01 thoi_gian_cho
  uv run python scripts/evaluate_agent.py --yes --no-cache   # tắt prompt caching để so sánh
Hồ sơ thử bị hủy sau mỗi lần chạy; kết quả nằm trong data/eval/.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from claimlens.agent_eval import (
    CachedEmbedder,
    Run,
    load_cases,
    passed,
    report,
    rolled_back_session,
    run_case,
)
from claimlens.ai import get_ai
from claimlens.config import get_settings
from claimlens.db import engine
from claimlens.embeddings import get_embedder

ROOT = Path(__file__).parents[2]
SAMPLES = ROOT / "samples"
RESULTS = ROOT / "data" / "eval"  # data/ không được commit


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description="Chấm agent")
    parser.add_argument("cases", nargs="*", help="id tình huống; bỏ trống là tất cả")
    parser.add_argument("--runs", type=int, default=3, help="số lần chạy mỗi tình huống")
    parser.add_argument("--yes", action="store_true", help="đồng ý gọi Claude thật (tốn tiền)")
    # BooleanOptionalAction: tự tạo cả --cache lẫn --no-cache.
    parser.add_argument(
        "--cache", action=argparse.BooleanOptionalAction, help="bật/tắt prompt caching"
    )
    args = parser.parse_args()

    settings = get_settings()
    if args.cache is not None:
        settings = settings.model_copy(update={"agent_prompt_cache": args.cache})
    cases = [c for c in load_cases(SAMPLES) if not args.cases or c.id in args.cases]
    if not cases or args.runs < 1:
        print("Không có gì để chạy")
        return
    if not args.yes:
        total = len(cases) * args.runs
        print(f"Sẽ chạy {total} lần agent bằng {settings.agent_model}. Thêm --yes để chạy thật.")
        return

    print(f"Prompt caching: {'bật' if settings.agent_prompt_cache else 'tắt'}")
    now = datetime.now()
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = RESULTS / f"agent-{now:%Y%m%d-%H%M%S}.json"
    embedder = CachedEmbedder(get_embedder())
    runs: list[Run] = []
    for case in cases:
        for number in range(1, args.runs + 1):
            with rolled_back_session(engine) as session:
                run = run_case(session, get_ai(), embedder, settings, case, SAMPLES, number)
            runs.append(run)
            # Ghi sau MỖI lần: dừng giữa chừng vẫn giữ được phần đã trả tiền.
            data = [r.model_dump(mode="json") for r in runs]
            saved.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            verdict = (
                "đạt" if passed(run) else f"sai {[k for k, v in run.grades.items() if v is False]}"
            )
            print(f"{len(runs):3}. {case.id} lần {number}: {verdict} ({run.seconds:.0f} giây)")

    text = report(cases, runs, settings, f"{now:%Y-%m-%d %H:%M}")
    saved.with_suffix(".md").write_text(text, encoding="utf-8")
    print(text)
    print(f"Đã lưu: {saved}")


if __name__ == "__main__":
    main()
