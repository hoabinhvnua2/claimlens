"""Kiểu dữ liệu và hàm nhỏ dùng chung cho các file sinh hồ sơ mẫu."""

from collections.abc import Callable
from dataclasses import dataclass, field

from PIL import Image
from reportlab.lib.styles import ParagraphStyle

# Font "Body" và "Bold" được nạp trong make_samples.register_fonts().
BODY = ParagraphStyle("body", fontName="Body", fontSize=10, leading=15)
TITLE = ParagraphStyle("title", fontName="Bold", fontSize=13, leading=20, alignment=1)
FOOTER = "Tài liệu giả lập để thử phần mềm. Không phải chứng từ thật."
BLANK = "................"


@dataclass
class Sample:
    name: str
    case: str  # tình huống đang thử, chỉ để người đọc code hiểu
    policy_id: str
    patient_name: str | None
    hospital: str
    admission_date: str | None  # dạng ISO "2026-12-01"
    discharge_date: str | None
    diagnosis: str | None
    items: list[tuple[str, int]]  # (nội dung, số tiền VND)
    printed_total: int | None = None  # chỉ đặt khi cố ý in tổng sai
    insurance_paid: int = 0  # phần BHYT trả
    photo: bool = False  # True: xuất ảnh JPG giả bản chụp
    # field(default_factory=list): mỗi object một list riêng, không dùng chung.
    warnings: list[str] = field(default_factory=list)
    group: str = "basic"  # "basic" là bộ đầu, "hard" là bộ có bẫy
    # Hàm vẽ nội dung riêng. Hàm cũng là một giá trị như trong JavaScript; None thì vẽ mẫu chuẩn.
    layout: Callable[["Sample"], list] | None = None
    # Hàm làm xấu ảnh (chỉ dùng khi photo=True). None thì nghiêng và mờ nhẹ.
    damage: Callable[[Image.Image], Image.Image] | None = None
    print_total: bool = True  # False: trên giấy không có dòng tổng nào

    @property  # gọi sample.total như thuộc tính, giống getter của TypeScript
    def total(self) -> int | None:
        if not self.print_total:
            return None
        if self.printed_total is not None:
            return self.printed_total
        return sum(amount for _, amount in self.items)


def money(amount: int) -> str:
    return f"{amount:,}".replace(",", ".")  # 10350000 -> "10.350.000"


def vn_date(iso: str | None) -> str:
    if iso is None:
        return "................"
    year, month, day = iso.split("-")
    return f"{day}/{month}/{year}"
