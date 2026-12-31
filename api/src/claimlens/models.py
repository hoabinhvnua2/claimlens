# KHÁI NIỆM: ORM với SQLModel
# - Là gì: class Python tương ứng một bảng, giống entity của TypeORM. SQLModel ghép SQLAlchemy
#   (nói chuyện với database) và Pydantic (kiểm tra dữ liệu).
# - Mạnh: một kiểu dùng cho cả bảng và API; ít viết SQL. Yếu: class table=True KHÔNG tự kiểm tra
#   dữ liệu khi tạo; che mất câu SQL thật.
# - Khi nào dùng: ứng dụng CRUD. Truy vấn phức tạp thì viết SQL.
# - Vì sao ở đây: hợp với FastAPI. Cách khác: SQLAlchemy thuần (dài hơn).
#
# KHÁI NIỆM: schema vào và ra (DTO)
# - Là gì: class không có table=True, quy định API nhận gì và trả gì. Giống DTO của NestJS.
# - Mạnh: trường nội bộ không lọt ra ngoài, client không sửa được trường cấm. Yếu: lặp tên trường.
# - Khi nào dùng: mọi API. Vì sao ở đây: file_path và tên người bệnh không được trả ra.

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any, Literal

from pgvector.sqlalchemy import Vector
from pydantic import BaseModel, ConfigDict, field_serializer
from sqlalchemy import JSON, BigInteger, Column, DateTime, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from claimlens.embeddings import DIMENSIONS
from claimlens.masking import mask_name

# Tiền là số nguyên VND. Dùng BigInteger vì cột integer thường chỉ chứa tới khoảng 2,1 tỷ.


# StrEnum: enum mà mỗi giá trị cũng là chuỗi, giống string enum của TypeScript.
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
    effective_date: date | None = None  # mốc tính thời gian chờ; None là chưa biết
    exclusions: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))


class Claim(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    policy_id: str | None = Field(default=None, foreign_key="policy.id")
    status: ClaimStatus = Field(default=ClaimStatus.UPLOADED, index=True)
    file_path: str  # dùng nội bộ, không bao giờ trả ra API
    original_name: str = ""
    media_type: str
    patient_name: str | None = None  # dữ liệu cá nhân
    hospital: str | None = None
    admission_date: date | None = None
    discharge_date: date | None = None
    diagnosis: str | None = None
    total_vnd: int | None = Field(default=None, sa_type=BigInteger)
    # default_factory=list: mỗi object có một list riêng. sa_column JSON: lưu list vào cột JSON.
    warnings: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    # KHÁI NIỆM: optimistic locking (khóa lạc quan)
    # - Là gì: mỗi lần dữ liệu hồ sơ đổi thì version tăng 1. Client gửi lại số version nó đã đọc;
    #   khác số trong database nghĩa là có người sửa ở giữa, server trả 409. Giống ETag và If-Match
    #   của HTTP, hoặc @VersionColumn() của TypeORM.
    # - Mạnh: không giữ khóa trong lúc người duyệt đọc giấy tờ. Yếu: người lưu sau phải làm lại.
    # - Khi nào dùng: nhiều người sửa được cùng một dòng nhưng ít khi trùng nhau.
    # - Vì sao ở đây: with_for_update chỉ khóa trong một request, không biết màn hình của người
    #   duyệt đã cũ. Khóa từ lúc mở hồ sơ thì ai quên đóng tab sẽ làm hồ sơ bị kẹt.
    version: int = Field(default=1, sa_column_kwargs={"server_default": "1"})
    created_at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )

    # Quan hệ một-nhiều, không phải cột. cascade_delete: xóa hồ sơ thì xóa luôn các dòng.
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


class ModelCall(SQLModel, table=True):
    """Số liệu của một lần gọi model (usage.py). Chỉ có số liệu, không có nội dung hồ sơ."""

    __tablename__ = "model_call"

    id: int | None = Field(default=None, primary_key=True)
    claim_id: int = Field(foreign_key="claim.id", index=True)
    purpose: str  # "extract", "agent" (một bước của agent) hoặc "search"
    model: str
    prompt: str | None = None  # mã của prompt; None với embedding
    # None là KHÔNG BIẾT (lời gọi lỗi, không nhận được số token), khác với 0.
    input_tokens: int | None = None
    output_tokens: int | None = None
    # Khi bật prompt caching, input_tokens KHÔNG gồm hai phần này. Tổng token vào là cả ba cộng lại.
    cache_write_tokens: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    cache_read_tokens: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    duration_ms: int = 0
    error: str | None = None  # loại lỗi hoặc lý do dừng; None là thành công
    at: datetime = Field(
        default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False)
    )


# KHÁI NIỆM: pgvector
# - Là gì: extension thêm kiểu cột "vector" và phép đo khoảng cách cho PostgreSQL.
# - Mạnh: vector nằm chung database với dữ liệu khác: lọc theo hợp đồng và xếp theo độ gần trong
#   MỘT câu SQL, có transaction. Yếu: hàng triệu vector thì cần chỉnh index; database chuyên dụng
#   (Qdrant, Pinecone) làm tốt hơn.
# - Khi nào dùng: đã có PostgreSQL và số vector vừa phải. Đúng trường hợp này.
class PolicyChunk(SQLModel, table=True):
    """Một đoạn điều khoản (ở đây mỗi Điều là một đoạn) và vector của nó."""

    __tablename__ = "policy_chunk"
    # Mỗi hợp đồng không thể có hai đoạn cùng số điều.
    __table_args__ = (UniqueConstraint("policy_id", "article"),)

    id: int | None = Field(default=None, primary_key=True)
    policy_id: str = Field(foreign_key="policy.id", index=True)
    article: int  # số Điều, để agent trích dẫn
    title: str
    content: str
    # Vector của hai model khác nhau KHÔNG so được với nhau, nên phải nhớ model nào tạo ra.
    embedding_model: str
    embedding: list[float] = Field(sa_column=Column(Vector(DIMENSIONS), nullable=False))


# ---------- Dữ liệu API nhận vào ----------


# BaseModel của Pydantic (không phải SQLModel) vì schema này không liên quan tới bảng nào.
class ClaimUpdate(BaseModel):
    # Trường lạ (ví dụ "status") bị từ chối bằng lỗi 422, thay vì lặng lẽ bỏ qua.
    model_config = ConfigDict(extra="forbid")

    # Bắt buộc: client quên gửi thì nhận 422, thay vì lặng lẽ ghi đè bản sửa của người khác.
    version: int
    # Các trường còn lại có mặc định None để client chỉ cần gửi trường muốn sửa.
    # pattern: không nhận dấu "*". API trả tên đã che ("N*** V***"); nếu client gửi nguyên chuỗi
    # đó lại thì tên thật trong database sẽ bị ghi đè mất.
    patient_name: str | None = Field(default=None, schema_extra={"pattern": r"^[^*]*$"})
    hospital: str | None = None
    admission_date: date | None = None
    discharge_date: date | None = None
    diagnosis: str | None = None
    total_vnd: int | None = Field(default=None, ge=0)  # ge=0: không nhận số âm


# ---------- Dữ liệu API trả ra ----------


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


# KHÁI NIỆM: phân trang theo trang (offset)
# - Là gì: client xin trang số N; server bỏ qua (N-1)*cỡ_trang dòng rồi lấy tiếp (OFFSET, LIMIT).
# - Mạnh: đơn giản, nhảy thẳng tới trang bất kỳ, biết tổng số trang. Yếu: trang càng xa càng chậm;
#   có dòng mới chen vào thì một dòng có thể hiện ở hai trang.
# - Cách khác: cursor ("lấy tiếp sau id X"): ổn định và nhanh hơn, nhưng không nhảy trang được.
# - Vì sao ở đây: số hồ sơ nhỏ, người duyệt cần biết còn bao nhiêu trang.
class ClaimPage(BaseModel):
    items: list[ClaimRead]
    total: int  # số hồ sơ khớp bộ lọc, để tính số trang
    counts: dict[ClaimStatus, int]  # số hồ sơ theo trạng thái, cho các tab


class DecisionRead(BaseModel):
    """Quyết định đã ghi của hồ sơ, lấy từ audit log."""

    actor: str
    at: datetime
    note: str | None  # đã che tên người bệnh từ lúc ghi log


class ExcludedItem(BaseModel):
    description: str
    amount_vnd: int
    articles: list[int] = []  # số Điều làm căn cứ; rỗng ở đề xuất ghi trước bài 19


class CitedClause(BaseModel):
    article: int
    title: str


class ProposalStep(BaseModel):
    tool: str
    ok: bool


class ProposalRead(BaseModel):
    """Đề xuất mới nhất của agent, lấy từ audit log. Chỉ để tham khảo, không phải quyết định."""

    recommendation: Literal["approve", "reject", "needs_more_info"]
    reason: str
    payout_vnd: int | None
    excluded: list[ExcludedItem]
    clauses: list[CitedClause] = []  # mọi Điều agent đã trích, kèm tiêu đề
    note_claim_ids: list[int] = []  # hồ sơ có ghi chú mà agent đã dựa vào
    steps: list[ProposalStep]  # không trả tham số model đã gửi
    at: datetime
    outdated: bool  # hồ sơ đã sửa sau khi agent đánh giá


class ClaimDetail(ClaimRead):
    admission_date: date | None
    discharge_date: date | None
    diagnosis: str | None
    line_items: list[LineItemRead]
    version: int  # client gửi lại số này khi sửa hoặc quyết định
    patient_name: str | None
    decision: DecisionRead | None = None  # None khi chưa ai duyệt
    proposal: ProposalRead | None = None  # None khi chưa chạy agent

    # KHÁI NIỆM: field_serializer
    # - Là gì: hàm đổi giá trị một trường ngay lúc xuất ra JSON, giống @Transform() của
    #   class-transformer.
    # - Mạnh: che ở MỘT chỗ, route nào trả ClaimDetail cũng được che. Yếu: nhìn route không thấy.
    # - Vì sao ở đây: database giữ tên thật (để đối chiếu), chỉ bản gửi ra ngoài bị che.
    @field_serializer("patient_name")
    def hide_patient_name(self, name: str | None) -> str | None:
        return mask_name(name)


# ========= Decision =======


# KHÁI NIỆM: Literal
# - Là gì: kiểu chỉ nhận đúng các giá trị được liệt kê, giống union "a" | "b" của TypeScript.
# - Mạnh: ngắn gọn; Pydantic tự trả 422 khi sai giá trị, /docs hiện sẵn các lựa chọn.
#   Yếu: không có tên để dùng lại hay duyệt qua các giá trị như enum.
# - Khi nào dùng: vài lựa chọn, chỉ dùng ở một chỗ. Dùng nhiều nơi thì chọn StrEnum.
# - Vì sao ở đây: người duyệt chỉ được chọn 2 trong số các trạng thái của ClaimStatus.
class DecisionIn(BaseModel):
    # Trường lạ (ví dụ "status") bị từ chối, client không tự đặt được trạng thái.
    model_config = ConfigDict(extra="forbid")

    # Không có giá trị mặc định nên bắt buộc phải gửi: body rỗng không thể thành "duyệt".
    decision: Literal["approved", "rejected"]
    version: int  # bản hồ sơ người duyệt đang nhìn thấy
    note: str | None = Field(default=None, max_length=500)  # lý do, tối đa 500 ký tự
