"""Che tên người bệnh trong chữ tự do: che đủ các cách viết, nhưng không che nhầm chữ khác."""

import unicodedata

import pytest

from claimlens.masking import mask_name_in_text


# Mỗi dòng là một ca: (đoạn chữ, kết quả mong đợi). Giải thích parametrize ở conftest.py.
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Nguyễn Văn Đan thiếu giấy", "N*** V*** D*** thiếu giấy"),
        ("nguyen van dan thiếu giấy", "N*** V*** D*** thiếu giấy"),
        ("BN NGUYỄN  VĂN\nĐAN.", "BN N*** V*** D***."),
        ("Anh Văn Đan, gọi lại", "Anh V*** D***, gọi lại"),
        ("Van Dan và Nguyen Van Dan", "V*** D*** và N*** V*** D***"),
    ],
)
def test_masks_common_spellings(text: str, expected: str) -> None:
    assert mask_name_in_text(text, "Nguyễn Văn Đan") == expected
    # Cùng đoạn chữ nhưng dấu nằm ở ký tự riêng (máy Mac hay tạo ra dạng này).
    assert mask_name_in_text(unicodedata.normalize("NFD", text), "Nguyễn Văn Đan") == expected


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Bảo đảm an toàn, ông An gọi lại", "Nguyễn Văn An"),  # một chữ đứng riêng thì không che
        ("Bác sĩ Nguyễn Văn Anh ký", "Nguyễn Văn An"),  # tên người khác
        ("Thiếu giấy ra viện", None),
        ("Thiếu giấy ra viện", " "),
    ],
)
def test_leaves_other_text_alone(text: str, name: str | None) -> None:
    assert mask_name_in_text(text, name) == text


def test_name_is_not_a_regex() -> None:
    # Dấu "." và "()" có nghĩa đặc biệt trong regex. Quên escape thì tên này gây lỗi hoặc che sai.
    assert mask_name_in_text("a.b (c) xong", "A.B (C)") == "A*** (*** xong"
