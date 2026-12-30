"""Chấm lời giải thích trong một file kết quả của evaluate_agent.py.

Chạy trong api/, theo ĐÚNG thứ tự này (FILE là data/eval/agent-....json):
  uv run python scripts/judge_agent.py FILE --sheet    # tạo phiếu chấm tay 10 trường hợp
  (mở file -hand.md để đọc, điền 1 hoặc 0 vào file -hand.csv)
  uv run python scripts/judge_agent.py FILE --yes      # judge chấm. TỐN TIỀN. Không in điểm
  uv run python scripts/judge_agent.py FILE --compare  # so điểm của bạn với judge
"""

import argparse
import csv
import json
import random
import sys
from pathlib import Path

from sqlmodel import Session

from claimlens.agent_eval import Run
from claimlens.ai import get_ai
from claimlens.db import engine
from claimlens.errors import ClaimError
from claimlens.evaluation import PRICES
from claimlens.judge import CRITERIA, judge, with_policy
from claimlens.retrieval import policy_clauses

PROPOSAL_FIELDS = {"recommendation", "reason", "payout_vnd", "excluded", "clauses"}
HAND_SIZE = 10


def clauses_of(run: Run) -> list[str]:
    with Session(engine) as session:
        return [c.content for c in policy_clauses(session, run.claim["policy_id"])]


def claim_of(run: Run) -> dict:
    with Session(engine) as session:
        return with_policy(session, run.claim)


def proposal_of(run: Run) -> dict:
    assert run.assessment is not None
    return run.assessment.model_dump(mode="json", include=PROPOSAL_FIELDS)


def key(run: Run) -> str:
    return f"{run.case_id}#{run.number}"


def make_sheet(runs: list[Run], sheet: Path, table: Path) -> None:
    if table.exists():
        print(f"{table} đã có, không ghi đè (tránh mất điểm bạn đã chấm)")
        return
    pool = [run for run in runs if run.number == 1 and run.assessment]
    # Random(0): lần nào cũng chọn cùng những trường hợp đó.
    chosen = random.Random(0).sample(pool, min(HAND_SIZE, len(pool)))
    lines = ["# Phiếu chấm tay", "", "Điền 1 (đạt) hoặc 0 (không đạt) vào file CSV cùng tên.", ""]
    lines += [f"- **{name}**: {text}" for name, text in CRITERIA.items()]
    for run in chosen:
        lines += ["", f"## {key(run)}", ""]
        for title, value in (("Hồ sơ", claim_of(run)), ("Đề xuất", proposal_of(run))):
            body = json.dumps(value, ensure_ascii=False, indent=2)
            lines += [f"**{title}**", "", "```json", body, "```", ""]
        lines.append(f"Điều khoản: samples/policies/{run.claim['policy_id']}.md")
    sheet.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # utf-8-sig: Excel trên Windows đọc đúng tiếng Việt.
    with table.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", *CRITERIA])
        writer.writerows([key(run), "", "", ""] for run in chosen)
    print(f"Đọc: {sheet}\nĐiền: {table}")


def run_judge(runs: list[Run], model: str, output: Path) -> None:
    results: dict[str, dict] = {}
    cost = 0.0
    for run in runs:
        try:
            verdict = judge(get_ai(), model, claim_of(run), proposal_of(run), clauses_of(run))
        except ClaimError as error:
            print(f"{key(run)}: {error}")
            continue
        results[key(run)] = verdict.model_dump()
        output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        price_in, price_out = PRICES.get(verdict.model, (0.0, 0.0))
        cost += (verdict.input_tokens * price_in + verdict.output_tokens * price_out) / 1_000_000
        print(f"{key(run)}: đã chấm")
    print(f"Đã lưu {len(results)} điểm vào {output}; chi phí ước tính {cost:.4f} USD")


def compare(table: Path, output: Path) -> None:
    judged = json.loads(output.read_text(encoding="utf-8"))
    with table.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    print(f"Judge cho đạt trên {len(judged)} trường hợp:")
    for name in CRITERIA:
        good = sum(item["verdict"][name] for item in judged.values())
        print(f"  {name}: {good}/{len(judged)}")
    print("So với điểm chấm tay:")
    notes = []
    for name in CRITERIA:
        pairs = [
            (row["id"], row[name].strip() == "1", judged[row["id"]]["verdict"][name])
            for row in rows
            if row[name].strip() in ("0", "1") and row["id"] in judged
        ]
        agreed = sum(mine == theirs for _, mine, theirs in pairs)
        print(f"  {name}: khớp {agreed}/{len(pairs)}")
        for case, mine, theirs in pairs:
            if mine != theirs:
                comment = judged[case]["verdict"]["comment"]
                notes.append(f"  {case} [{name}] bạn: {int(mine)}, judge: {int(theirs)}. {comment}")
    print("\n".join(["Chỗ lệch:", *notes]) if notes else "Không lệch chỗ nào")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description="Chấm lời giải thích của agent")
    parser.add_argument("results", type=Path, help="file JSON của evaluate_agent.py")
    parser.add_argument("--sheet", action="store_true", help="tạo phiếu chấm tay")
    parser.add_argument("--compare", action="store_true", help="so điểm tay với judge")
    parser.add_argument("--yes", action="store_true", help="đồng ý gọi judge thật (tốn tiền)")
    parser.add_argument("--all-runs", action="store_true", help="chấm mọi lần, không chỉ lần 1")
    parser.add_argument("--model", default="claude-sonnet-5-6")
    args = parser.parse_args()

    raw = json.loads(args.results.read_text(encoding="utf-8"))
    runs = [Run.model_validate(item) for item in raw]
    stem = args.results.with_suffix("")
    sheet, table = Path(f"{stem}-hand.md"), Path(f"{stem}-hand.csv")
    output = Path(f"{stem}-judge.json")

    if args.sheet:
        make_sheet(runs, sheet, table)
    elif args.compare:
        compare(table, output)
    else:
        picked = [r for r in runs if r.assessment and (args.all_runs or r.number == 1)]
        if not args.yes:
            print(f"Sẽ gọi {args.model} {len(picked)} lần. Thêm --yes để chạy thật.")
            return
        run_judge(picked, args.model, output)


if __name__ == "__main__":
    main()
