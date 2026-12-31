"""Ghi thẳng một hồ sơ GIẢ vào database dev để thử ngoại lệ biến chứng thai sản (P-002, Điều 9).

Chạy trong api/:  uv run python scripts/make_agent_claim.py
Không qua PDF và trích xuất, nên không tốn tiền; màn hình duyệt sẽ không có file để xem.

Kết quả đúng: không loại dòng nào, vì băng huyết sau sinh là biến chứng thai sản theo Điều 2.
Chi trả đủ 4.000.000 (hợp đồng còn hạn mức 5.000.000).
"""

import sys
from datetime import date

from sqlmodel import Session

from claimlens.db import engine
from claimlens.models import Claim, ClaimStatus, LineItem
from claimlens.rules import check_claim

ITEMS = [
    ("Thủ thuật cầm máu sau sinh", 2_500_000),
    ("Truyền máu", 900_000),
    ("Tiền giường 2 ngày", 600_000),
]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  # console Windows
    claim = Claim(
        policy_id="P-002",
        status=ClaimStatus.NEEDS_REVIEW,
        file_path="khong-co-file.pdf",
        media_type="application/pdf",
        patient_name="Tran Thi Mau",  # tên bịa
        hospital="Bệnh viện Mẫu",
        admission_date=date(2026, 11, 10),
        discharge_date=date(2026, 11, 12),
        diagnosis="Băng huyết sau sinh",
        total_vnd=sum(amount for _, amount in ITEMS),
    )
    claim.line_items = [LineItem(description=text, amount_vnd=amount) for text, amount in ITEMS]
    claim.warnings = check_claim(claim)

    with Session(engine) as session:
        session.add(claim)
        session.commit()
        print(f"Đã tạo hồ sơ số {claim.id}, cảnh báo: {claim.warnings}")


if __name__ == "__main__":
    main()
