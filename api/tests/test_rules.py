# KHÁI NIỆM: viết test trước (TDD)
# - Là gì: viết test mô tả hành vi mong muốn, thấy nó ĐỎ, rồi mới viết code cho XANH.
# - Mạnh: buộc nghĩ rõ đầu vào, đầu ra trước; biết test thật sự bắt được lỗi. Yếu: chậm khi
#   chưa biết mình muốn gì.
# - Khi nào dùng: luật rõ ràng như ở đây. Không hợp khi còn đang thử giao diện.

import json
from datetime import date
from pathlib import Path

import pytest

from claimlens.rules import check_claim, find_problems
from claimlens.schemas import ClaimData, ExtractedItem

SAMPLES = Path(__file__).parents[2] / "samples"
MANIFEST = json.loads((SAMPLES / "manifest.json").read_text(encoding="utf-8"))


# Hàm tạo hồ sơ KHÔNG có lỗi nào; mỗi test chỉ đổi đúng thứ nó muốn thử. Nhờ vậy cảnh báo sinh ra
# chắc chắn là do chỗ vừa đổi. "**changes": nhận mọi tham số đặt tên thành một dict.
def clean_claim(**changes: object) -> ClaimData:
    data = ClaimData(
        patient_name="Nguyen Van An",
        hospital="A",
        admission_date=date(2026, 10, 1),
        discharge_date=date(2026, 10, 3),
        diagnosis="Flu",
        total_vnd=300,
        line_items=[ExtractedItem(description="Room", amount_vnd=300)],
    )
    return data.model_copy(update=changes)


def codes(data: ClaimData) -> list[str]:
    return [problem.code for problem in find_problems(data)]


def test_clean_claim_has_no_warnings() -> None:
    assert check_claim(clean_claim()) == []


@pytest.mark.parametrize(
    "field",
    ["patient_name", "hospital", "admission_date", "discharge_date", "diagnosis", "total_vnd"],
)
def test_missing_field_is_reported(field: str) -> None:
    # "**{field: None}": mở dict thành tham số, vì tên trường nằm trong biến, như { [field]: null }.
    assert codes(clean_claim(**{field: None})) == [f"missing_{field}"]


def test_total_mismatch_shows_both_amounts() -> None:
    [warning] = check_claim(clean_claim(total_vnd=6_800_000))

    assert "6.800.000" in warning and "300" in warning


def test_claim_without_lines_is_reported() -> None:
    assert codes(clean_claim(line_items=[])) == ["missing_line_items"]


def test_same_day_discharge_is_allowed() -> None:
    assert codes(clean_claim(discharge_date=date(2026, 10, 1))) == []


def test_discharge_before_admission() -> None:
    assert codes(clean_claim(discharge_date=date(2026, 9, 30))) == ["discharge_before_admission"]


# Đáp án của 8 hồ sơ mẫu phải ra đúng các cảnh báo đã ghi trong manifest.json.
@pytest.mark.parametrize("entry", MANIFEST, ids=[entry["file"] for entry in MANIFEST])
def test_samples_give_the_expected_warnings(entry: dict) -> None:
    text = (SAMPLES / entry["expected"]).read_text(encoding="utf-8")

    assert codes(ClaimData.model_validate_json(text)) == entry["expected_warnings"]
