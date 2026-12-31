"""Chấm agent trên samples/agent_cases.json. MỖI LẦN CHẠY TỐN TIỀN.

Chạy trong api/ (cần database đã migrate, seed và index điều khoản):
  uv run python scripts/evaluate_agent.py                     # chỉ cho biết sẽ chạy gì
  uv run python scripts/evaluate_agent.py --yes               # 20 tình huống, mỗi cái 3 lần
  uv run python scripts/evaluate_agent.py --yes --runs 1 hoso_01 thoi_gian_cho
  uv run python scripts/evaluate_agent.py --yes --no-cache   # tắt prompt caching để so sánh
  uv run python scripts/evaluate_agent.py --yes --gate       # eval hồi quy: 5 tình huống x 3 lần
  uv run python scripts/evaluate_agent.py --yes --gate --prompt-file ../samples/prompts/agent_broken.txt
Hồ sơ thử bị hủy sau mỗi lần chạy; kết quả nằm trong data/eval/.
--memory dùng samples/memory_cases.json; thêm --no-notes để đo khi agent không có ghi chú nào.
--gate không đạt ngưỡng thì thoát với mã 1. Mã khác 0 là cách một lệnh báo hỏng (giống
process.exit(1) của Node), GitHub Actions dựa vào đó để đánh dấu đỏ.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from claimlens.agent import SYSTEM_PROMPT
from claimlens.agent_eval import (
    GATE_CASES,
    GATE_RUNS,
    CachedEmbedder,
    Run,
    gate_problems,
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
    parser.add_argument("--runs", type=int, help="số lần chạy mỗi tình huống, mặc định 3")
    parser.add_argument("--yes", action="store_true", help="đồng ý gọi Claude thật (tốn tiền)")
    # BooleanOptionalAction: tự tạo cả --cache lẫn --no-cache.
    parser.add_argument(
        "--cache", action=argparse.BooleanOptionalAction, help="bật/tắt prompt caching"
    )
    parser.add_argument(
        "--gate", action="store_true", help="chạy bộ nhỏ, kém ngưỡng thì mã thoát 1"
    )
    parser.add_argument("--prompt-file", type=Path, help="dùng system prompt trong file này")
    parser.add_argument("--memory", action="store_true", help="chạy các tình huống có ghi chú cũ")
    parser.add_argument("--no-notes", action="store_true", help="bỏ ghi chú cũ, để so sánh")
    args = parser.parse_args()
    if args.gate and (args.cases or args.runs is not None or args.memory):
        # Ngưỡng chỉ đúng với đúng bộ tình huống và số lần đã đo.
        parser.error("--gate tự chọn tình huống và số lần chạy")
    wanted = GATE_CASES if args.gate else args.cases
    runs_per_case = GATE_RUNS if args.gate or args.runs is None else args.runs
    prompt = args.prompt_file.read_text(encoding="utf-8") if args.prompt_file else SYSTEM_PROMPT

    settings = get_settings()
    if args.cache is not None:
        settings = settings.model_copy(update={"agent_prompt_cache": args.cache})
    file = "memory_cases.json" if args.memory else "agent_cases.json"
    cases = [c for c in load_cases(SAMPLES, file) if not wanted or c.id in wanted]
    if args.no_notes:
        for case in cases:
            case.past_notes = []
            case.expect.notes = None  # không có ghi chú thì không chấm việc nêu nguồn
    if not cases or runs_per_case < 1:
        print("Không có gì để chạy")
        return
    if not args.yes:
        total = len(cases) * runs_per_case
        print(f"Sẽ chạy {total} lần agent bằng {settings.agent_model}. Thêm --yes để chạy thật.")
        return

    print(f"Prompt caching: {'bật' if settings.agent_prompt_cache else 'tắt'}")
    now = datetime.now()
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = RESULTS / f"agent-{now:%Y%m%d-%H%M%S}.json"
    embedder = CachedEmbedder(get_embedder())
    runs: list[Run] = []
    # Danh sách phẳng (tình huống, lần thứ mấy): chỉ còn một vòng lặp nên break là dừng hẳn.
    jobs = [(case, number) for case in cases for number in range(1, runs_per_case + 1)]
    for case, number in jobs:
        with rolled_back_session(engine) as session:
            run = run_case(session, get_ai(), embedder, settings, case, SAMPLES, number, prompt)
        runs.append(run)
        # Ghi sau MỖI lần: dừng giữa chừng vẫn giữ được phần đã trả tiền.
        data = [r.model_dump(mode="json") for r in runs]
        saved.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        verdict = (
            "đạt" if passed(run) else f"sai {[k for k, v in run.grades.items() if v is False]}"
        )
        # flush: in ra ngay, để theo dõi được khi chạy trong CI.
        print(
            f"{len(runs):3}. {case.id} lần {number}: {verdict} ({run.seconds:.0f} giây)", flush=True
        )
        if args.gate and gate_problems(cases, runs):
            break  # chắc chắn không đạt, không trả tiền cho các lần còn lại

    text = report(cases, runs, settings, f"{now:%Y-%m-%d %H:%M}", prompt)
    problems = gate_problems(cases, runs) if args.gate else []
    if args.gate:
        text += f"\n**Gate: {'KHÔNG ĐẠT, ' + '; '.join(problems) if problems else 'ĐẠT'}** "
        text += f"({len(runs)}/{len(jobs)} lần đã chạy)\n"
    saved.with_suffix(".md").write_text(text, encoding="utf-8")
    print(text)
    print(f"Đã lưu: {saved}")
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
