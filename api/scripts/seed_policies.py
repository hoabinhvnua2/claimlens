"""Load two made-up policies. Safe to run more than once."""

# KHÁI NIỆM: session.merge
# - Là gì: chưa có id thì thêm mới, có rồi thì cập nhật (upsert), giống upsert của Prisma.
# - Mạnh: chạy lại nhiều lần không trùng. Yếu: mỗi dòng thêm một câu SELECT, chậm nếu dữ liệu lớn.
# - Vì sao ở đây: chỉ có hai hợp đồng.

from datetime import date

from sqlmodel import Session

from claimlens.db import engine
from claimlens.models import Policy

POLICIES = [
    Policy(
        id="P-001",
        effective_date=date(2025, 1, 1),
        deductible_vnd=500_000,
        coverage_percent=80,
        annual_limit_vnd=50_000_000,
        exclusions=["Giường dịch vụ theo yêu cầu", "Suất ăn", "Giấy tờ hành chính"],
    ),
    Policy(
        id="P-002",
        effective_date=date(2025, 1, 1),
        deductible_vnd=0,
        coverage_percent=100,
        annual_limit_vnd=20_000_000,
        used_vnd=15_000_000,
        exclusions=["Thai sản và sinh con"],
    ),
]


def main() -> None:
    with Session(engine) as session:
        for policy in POLICIES:
            session.merge(policy)  # thêm mới, hoặc cập nhật dòng cùng id
        session.commit()
    print(f"Seeded {len(POLICIES)} policies")


# Chỉ chạy main() khi gọi trực tiếp file này, không chạy khi file khác import nó.
if __name__ == "__main__":
    main()
