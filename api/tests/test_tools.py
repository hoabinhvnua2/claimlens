"""Các tool của agent: tính tiền đúng, che tên, và từ chối tham số sai. Không cần client Claude."""

from datetime import date
from typing import Any

import pytest
from sqlmodel import Session
from test_retrieval import FakeEmbedder

from claimlens.errors import ClaimError
from claimlens.models import Claim, ClaimStatus, LineItem, Policy
from claimlens.retrieval import index_policy
from claimlens.tools import TOOLS, calculate_payout, get_claim, get_policy, run_tool

# Các dòng của samples/hoso_01: tổng 10.350.000.
HOSO_01 = [
    ("Phẫu thuật nội soi cắt ruột thừa", 5_800_000),
    ("Tiền giường 4 ngày", 1_600_000),
    ("Xét nghiệm máu", 750_000),
    ("Siêu âm ổ bụng", 300_000),
    ("Thuốc và dịch truyền", 1_900_000),
]


# Các hàm add_... tạo dữ liệu mẫu hợp lệ; test chỉ truyền thứ nó muốn khác đi. File test khác import
# lại được (from test_tools import ...), vì pytest cho phép import giữa các file trong tests/.
def add_policy(session: Session, **changes: Any) -> Policy:
    values: dict[str, Any] = {
        "id": "P-TEST",
        "deductible_vnd": 500_000,
        "coverage_percent": 80,
        "annual_limit_vnd": 50_000_000,
        "exclusions": ["Suất ăn"],
        "effective_date": date(2025, 1, 1),
    }
    policy = Policy(**(values | changes))  # "|" gộp hai dict, bên phải thắng
    session.add(policy)
    session.flush()  # ghi xuống database nhưng chưa commit, để khóa ngoại của claim thấy được
    return policy


def add_claim(session: Session, items: list[tuple[str, int]], **changes: Any) -> Claim:
    values: dict[str, Any] = {
        "policy_id": "P-TEST",
        "status": ClaimStatus.NEEDS_REVIEW,
        "file_path": "x.pdf",
        "media_type": "application/pdf",
        "patient_name": "Lê Minh Khang",
    }
    claim = Claim(**(values | changes))
    claim.line_items = [LineItem(description=text, amount_vnd=amount) for text, amount in items]
    session.add(claim)
    session.flush()
    return claim


CLAUSES = """# Hợp đồng thử
## Điều 1. Quyền lợi phẫu thuật
Chi trả chi phí phẫu thuật.
## Điều 2. Loại trừ suất ăn
Không chi trả suất ăn.
"""


def add_clauses(session: Session, policy_id: str = "P-TEST", text: str = CLAUSES) -> None:
    index_policy(session, FakeEmbedder(), policy_id, text)


def ids_of(claim: Claim) -> list[int]:
    return [item.id for item in claim.line_items if item.id is not None]


def test_payout_of_hoso_01(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None

    result = calculate_payout(session, claim.id, [])

    # (10.350.000 - 500.000) x 80%
    assert result["payout_vnd"] == 7_880_000


def test_excluded_line_is_subtracted_once(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None
    bed = ids_of(claim)[1]

    result = calculate_payout(session, claim.id, [bed, bed])

    assert result["excluded_vnd"] == 1_600_000
    assert result["payout_vnd"] == (10_350_000 - 1_600_000 - 500_000) * 80 // 100


def test_payout_stops_at_what_is_left_of_the_annual_limit(session: Session) -> None:
    add_policy(session, annual_limit_vnd=20_000_000, used_vnd=15_000_000)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None

    assert calculate_payout(session, claim.id, [])["payout_vnd"] == 5_000_000


def test_payout_is_never_negative(session: Session) -> None:
    add_policy(session, deductible_vnd=99_000_000)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None

    assert calculate_payout(session, claim.id, [])["payout_vnd"] == 0


def test_line_of_another_claim_is_refused(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    other = add_claim(session, [("Thuốc", 1_000)])
    assert claim.id is not None

    # Khối này PHẢI ném ClaimError có câu đó; không ném thì test hỏng. Xem pytest.raises ở conftest.
    with pytest.raises(ClaimError, match="Không có dòng chi phí"):
        calculate_payout(session, claim.id, ids_of(other))


def test_claim_without_policy_cannot_be_calculated(session: Session) -> None:
    claim = add_claim(session, HOSO_01, policy_id=None)
    assert claim.id is not None

    with pytest.raises(ClaimError, match="chưa có số hợp đồng"):
        run_tool(session, FakeEmbedder(), claim.id, "calculate_payout", {"excluded_item_ids": []})


def test_patient_name_never_reaches_the_model(session: Session) -> None:
    add_policy(session)
    claim = add_claim(
        session,
        [("Suất ăn cho LE MINH KHANG", 90_000)],
        hospital="Bệnh viện A",
        diagnosis="Lê Minh Khang bị viêm ruột thừa",
        admission_date=date(2026, 11, 2),
    )
    assert claim.id is not None

    result = get_claim(session, claim.id)

    assert result["patient"] == "L*** M*** K***"
    assert "khang" not in str(result).lower()
    assert result["admission_date"] == "2026-11-02"


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_claim", {"claim_id": 999}),  # model không được chọn hồ sơ
        ("get_policy", {"policy_id": "P-002"}),  # cũng không được chọn hợp đồng
        ("calculate_payout", {"excluded_item_ids": "tất cả"}),
        ("calculate_payout", {}),
        ("search_policy", {"queries": []}),
        ("search_policy", {"queries": ["a"] * 7}),
        ("search_policy", {"queries": ["a"], "policy_id": "P-002"}),
        ("approve_claim", {}),  # không có tool nào duyệt hồ sơ
    ],
)
def test_bad_tool_calls_are_refused(session: Session, name: str, arguments: dict[str, Any]) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None

    with pytest.raises(ClaimError):
        run_tool(session, FakeEmbedder(), claim.id, name, arguments)


def test_the_model_is_offered_read_and_calculate_tools_only() -> None:
    names = [tool["name"] for tool in TOOLS]
    assert names == [
        "get_claim",
        "get_policy",
        "search_policy",
        "recall_notes",
        "calculate_payout",
    ]


# Kế thừa bản giả và ghi lại mỗi lần gọi, để đếm số request. super().embed: gọi hàm của lớp cha.
class CountingEmbedder(FakeEmbedder):
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts, input_type):  # type: ignore[no-untyped-def]
        self.calls.append(texts)
        return super().embed(texts, input_type)


def test_search_reads_only_the_policy_of_the_claim_in_one_request(session: Session) -> None:
    add_policy(session)
    add_policy(session, id="P-OTHER")
    add_clauses(session)
    add_clauses(session, "P-OTHER", "## Điều 9. Loại trừ suất ăn\nĐiều của hợp đồng khác.")
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None
    embedder = CountingEmbedder()
    queries = ["suất ăn", "phẫu thuật"]

    result = run_tool(session, embedder, claim.id, "search_policy", {"queries": queries})

    # Hai câu nhưng một request, và mỗi Điều chỉ xuất hiện một lần.
    assert embedder.calls == [queries]
    assert sorted(found["article"] for found in result["articles"]) == [1, 2]


def test_search_in_a_policy_without_clauses_is_an_error(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None

    with pytest.raises(ClaimError, match="chưa có điều khoản"):
        run_tool(session, FakeEmbedder(), claim.id, "search_policy", {"queries": ["suất ăn"]})


def test_the_short_exclusion_list_is_not_given_to_the_model(session: Session) -> None:
    add_policy(session)

    assert "exclusions" not in get_policy(session, "P-TEST")


def test_code_counts_the_days_from_the_policy_start(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01, admission_date=date(2025, 1, 11))
    assert claim.id is not None

    result = run_tool(session, FakeEmbedder(), claim.id, "get_policy", {})

    assert result["effective_date"] == "2025-01-01"
    assert result["days_from_effective_to_admission"] == 10
