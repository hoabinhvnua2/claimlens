from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, BigInteger, Column, DateTime
from sqlmodel import Field, Relationship, SQLModel

# Money is whole VND. It uses BigInteger because a normal integer column stops
# at about 2.1 billion.


class ClaimStatus(StrEnum):
    UPLOADED = "uploaded"
    EXTRACTING = "extracting"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


def utcnow() -> datetime:
    return datetime.now(UTC)


class Policy(SQLModel, table=True):
    id: str = Field(primary_key=True)  # e.g. "P-001"
    deductible_vnd: int = Field(sa_type=BigInteger)
    coverage_percent: int
    annual_limit_vnd: int = Field(sa_type=BigInteger)
    used_vnd: int = Field(default=0, sa_type=BigInteger)
    exclusions: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))


class Claim(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    policy_id: str | None = Field(default=None, foreign_key="policy.id")
    status: ClaimStatus = Field(default=ClaimStatus.UPLOADED, index=True)
    file_path: str  # internal, never returned by the API
    original_name: str = ""
    media_type: str
    patient_name: str | None = None  # personal data
    hospital: str | None = None
    admission_date: date | None = None
    discharge_date: date | None = None
    diagnosis: str | None = None
    total_vnd: int | None = Field(default=None, sa_type=BigInteger)
    warnings: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )

    line_items: list["LineItem"] = Relationship(back_populates="claim", cascade_delete=True)


class LineItem(SQLModel, table=True):
    __tablename__ = "line_item"

    id: int | None = Field(default=None, primary_key=True)
    claim_id: int = Field(foreign_key="claim.id", index=True)
    description: str
    amount_vnd: int = Field(sa_type=BigInteger)

    claim: Claim | None = Relationship(back_populates="line_items")


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_log"

    id: int | None = Field(default=None, primary_key=True)
    claim_id: int = Field(foreign_key="claim.id", index=True)
    action: str
    actor: str
    changes: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


# ---------- API responses ----------


class LineItemRead(SQLModel):
    description: str
    amount_vnd: int


class ClaimRead(SQLModel):
    id: int
    policy_id: str | None
    status: ClaimStatus
    hospital: str | None
    total_vnd: int | None
    warnings: list[str]
    created_at: datetime


class ClaimDetail(ClaimRead):
    admission_date: date | None
    discharge_date: date | None
    diagnosis: str | None
    line_items: list[LineItemRead]
