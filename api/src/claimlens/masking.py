# KHÁI NIỆM: regex (module re)
# - Là gì: tìm và thay chuỗi theo mẫu, giống RegExp của JavaScript.
# - Mạnh: thay được mà không phân biệt hoa thường. Yếu: khó đọc, ký tự đặc biệt phải escape.
# - Khi nào dùng: khi str.replace không đủ.
# - Vì sao ở đây: người duyệt có thể gõ tên bệnh nhân bằng chữ hoa hoặc chữ thường.

import re
import unicodedata


def mask_name(name: str | None) -> str | None:
    # "Nguyễn Văn An" -> "N*** V*** A***". Số dấu * cố định để không lộ độ dài tên.
    if name is None:
        return None
    return " ".join(f"{word[0]}***" for word in name.split())


def fold(text: str) -> str:
    """Bỏ dấu và viết thường: "Nguyễn" -> "nguyen". Mỗi ký tự vào cho đúng một ký tự ra."""
    # NFD tách "ễ" thành "e" và các dấu đi kèm, nên ký tự đầu tiên là chữ gốc.
    # "đ" là một chữ riêng, NFD không tách được, phải đổi tay.
    letters = (unicodedata.normalize("NFD", char)[0].lower()[0] for char in text)
    return "".join("d" if letter == "đ" else letter for letter in letters)


def mask_name_in_text(text: str, name: str | None) -> str:
    """Che tên người bệnh trong một đoạn chữ, kể cả viết không dấu hoặc thừa khoảng trắng.

    Che cả phần đuôi từ hai chữ trở lên ("Văn An"). Giới hạn: không che một chữ đứng riêng ("An",
    vì sẽ hỏng "an toàn"), tên gõ sai, và không che được gì khi hồ sơ chưa có tên.
    """
    # NFC: gộp chữ và dấu thành một ký tự, để vị trí trong bản bỏ dấu khớp với bản gốc.
    text = unicodedata.normalize("NFC", text)
    words = [re.escape(fold(word)) for word in unicodedata.normalize("NFC", name or "").split()]
    if not words:
        return text

    # Tên đầy đủ trước, rồi các phần đuôi ngắn dần: regex thử từ trái sang phải.
    # \s+ cho phép nhiều khoảng trắng giữa hai chữ.
    tails = [words] + [words[start:] for start in range(1, len(words) - 1)]
    names = "|".join(r"\s+".join(tail) for tail in tails)
    # (?<!\w) và (?!\w): chỉ khớp nguyên chữ, "Van An" không khớp trong "Van Anh".
    pattern = rf"(?<!\w)(?:{names})(?!\w)"

    # Tìm trên bản bỏ dấu nhưng cắt ghép trên bản gốc, để phần còn lại của ghi chú giữ nguyên dấu.
    result = ""
    end = 0
    for match in re.finditer(pattern, fold(text)):
        result += text[end : match.start()] + (mask_name(match.group()) or "").upper()
        end = match.end()
    return result + text[end:]
