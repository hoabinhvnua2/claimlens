"""In chi phí, độ trễ và lỗi của các lần gọi model đã ghi. Chỉ đọc database, KHÔNG tốn tiền.

Chạy trong api/:
  uv run python scripts/usage_report.py              # mọi hồ sơ
  uv run python scripts/usage_report.py --claim 4    # một hồ sơ
"""

import argparse
import sys

from sqlmodel import Session, col, select

from claimlens.db import engine
from claimlens.models import ModelCall
from claimlens.usage_report import report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description="Báo cáo chi phí và độ trễ")
    parser.add_argument("--claim", type=int, help="chỉ xem một hồ sơ")
    args = parser.parse_args()

    query = select(ModelCall).order_by(col(ModelCall.id))
    if args.claim is not None:
        query = query.where(ModelCall.claim_id == args.claim)
    with Session(engine) as session:
        print(report(session.exec(query).all()))


if __name__ == "__main__":
    main()
