# KHÁI NIỆM: regex (module re)
# - Là gì: tìm và thay chuỗi theo mẫu, giống RegExp của JavaScript.
# - Mạnh: thay được mà không phân biệt hoa thường. Yếu: khó đọc, ký tự đặc biệt phải escape.
# - Khi nào dùng: khi str.replace không đủ.
# - Vì sao ở đây: người duyệt có thể gõ tên bệnh nhân bằng chữ hoa hoặc chữ thường.

import re


def mask_name(name: str | None) -> str | None:
    # "Nguyễn Văn An" -> "N*** V*** A***". Số dấu * cố định để không lộ độ dài tên.
    if name is None:
        return None
    return " ".join(f"{word[0]}***" for word in name.split())


def mask_name_in_text(text: str, name: str | None) -> str:
    # Che tên người bệnh nếu nó xuất hiện trong một đoạn chữ.
    # Giới hạn: không bắt được tên viết thiếu (chỉ "An"), không dấu, hoặc gõ sai.
    if not name:
        return text
    masked = mask_name(name) or ""
    # re.escape: coi tên là chữ thường, không phải ký hiệu regex.
    return re.sub(re.escape(name), masked, text, flags=re.IGNORECASE)
