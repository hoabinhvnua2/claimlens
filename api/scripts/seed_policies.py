"""Load two made-up policies. Safe to run more than once."""

from sqlmodel import Session

from claimlens.db import engine
from claimlens.models import Policy

POLICIES = [
    Policy(
        id="P-001",
        deductible_vnd=500_000,
        coverage_percent=80,
        annual_limit_vnd=50_000_000,
        exclusions=["Giường dịch vụ theo yêu cầu", "Suất ăn", "Giấy tờ hành chính"],
    ),
    Policy(
        id="P-002",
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
            session.merge(policy)  # insert, or update the row with the same id
        session.commit()
    print(f"Seeded {len(POLICIES)} policies")


if __name__ == "__main__":
    main()
