"""Sinh 8 hồ sơ viện phí giả, đáp án và manifest vào thư mục samples/.

Chạy trong api/: uv run python scripts/make_samples.py
"""

# KHÁI NIỆM: ground truth (đáp án chuẩn)
# - Là gì: kết quả đúng được định sẵn để chấm AI.
# - Mạnh: đo được bằng số. Yếu: hồ sơ tự sinh sạch hơn hồ sơ thật, điểm sẽ lạc quan.
# - Khi nào dùng: mọi lúc cần biết AI đúng hay sai.
# - Vì sao ở đây: PDF và đáp án sinh từ CÙNG một dữ liệu nên không lệch nhau.
#
# KHÁI NIỆM: dataclass
# - Là gì: class chỉ để chứa dữ liệu; Python tự viết hàm khởi tạo. Giống interface của TypeScript.
# - Mạnh: gõ sai tên trường là lỗi ngay. Yếu: không kiểm tra kiểu khi chạy như Pydantic.
# - Vì sao ở đây: dữ liệu do mình viết, không cần kiểm tra chặt. Cách khác: dict (dễ gõ sai khóa).
#
# KHÁI NIỆM: reportlab (vẽ PDF) và pypdfium2 + Pillow (PDF thành ảnh)
# - Mạnh: bảng dài tự ngắt trang. Yếu: API cũ; phải tự nạp font mới viết được tiếng Việt.
# - Vì sao ở đây: cần PDF có chữ thật và một bản "chụp" nghiêng, mờ.

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pypdfium2
from PIL import Image, ImageFilter
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

SAMPLES = Path(__file__).parents[2] / "samples"

# Font có dấu tiếng Việt: thử lần lượt Windows rồi Linux.
FONTS = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
]


@dataclass
class Sample:
    name: str
    case: str  # tình huống đang thử, chỉ để người đọc code hiểu
    policy_id: str
    patient_name: str | None
    hospital: str
    admission_date: str | None  # dạng ISO "2026-12-01"
    discharge_date: str | None
    diagnosis: str
    items: list[tuple[str, int]]  # (nội dung, số tiền VND)
    printed_total: int | None = None  # chỉ đặt khi cố ý in tổng sai
    insurance_paid: int = 0  # phần BHYT trả
    photo: bool = False  # True: xuất ảnh JPG giả bản chụp
    # field(default_factory=list): mỗi object một list riêng, không dùng chung.
    warnings: list[str] = field(default_factory=list)

    @property  # gọi sample.total như thuộc tính, giống getter của TypeScript
    def total(self) -> int:
        if self.printed_total is not None:
            return self.printed_total
        return sum(amount for _, amount in self.items)


def childbirth_items() -> list[tuple[str, int]]:
    # 42 dòng: thử xem AI có đọc đủ một bảng dài qua nhiều trang không.
    items = [("Phẫu thuật lấy thai", 6_500_000), ("Gây tê tủy sống", 1_200_000)]
    for day in range(1, 6):  # 5 ngày, mỗi ngày 8 dòng
        items += [
            (f"Tiền giường khoa sản ngày {day}", 450_000),
            (f"Công chăm sóc mẹ ngày {day}", 120_000),
            (f"Công chăm sóc trẻ sơ sinh ngày {day}", 110_000),
            (f"Thuốc giảm đau ngày {day}", 85_000),
            (f"Thuốc kháng sinh ngày {day}", 160_000),
            (f"Dịch truyền ngày {day}", 70_000),
            (f"Vật tư thay băng ngày {day}", 45_000),
            (f"Suất ăn ngày {day}", 90_000),
        ]
    return items


SAMPLE_LIST = [
    Sample(
        name="hoso_01",
        case="Sạch",
        policy_id="P-001",
        patient_name="Lê Minh Khang",
        hospital="Bệnh viện Đa khoa Mẫu Đơn",
        admission_date="2026-11-02",
        discharge_date="2026-11-06",
        diagnosis="Viêm ruột thừa cấp",
        items=[
            ("Phẫu thuật nội soi cắt ruột thừa", 5_800_000),
            ("Tiền giường 4 ngày", 1_600_000),
            ("Xét nghiệm máu", 750_000),
            ("Siêu âm ổ bụng", 300_000),
            ("Thuốc và dịch truyền", 1_900_000),
        ],
    ),
    Sample(
        name="hoso_02",
        case="Tổng in sai",
        policy_id="P-001",
        patient_name="Phạm Thu Hà",
        hospital="Bệnh viện Đa khoa Hướng Dương",
        admission_date="2026-10-12",
        discharge_date="2026-10-15",
        diagnosis="Viêm phổi",
        items=[
            ("Tiền giường 3 ngày", 1_200_000),
            ("Chụp X-quang phổi", 280_000),
            ("Xét nghiệm máu", 650_000),
            ("Thuốc kháng sinh", 3_500_000),
            ("Suất ăn", 450_000),
        ],
        printed_total=6_800_000,  # các dòng cộng lại chỉ là 6.080.000
        warnings=["total_mismatch"],
    ),
    Sample(
        name="hoso_03",
        case="Chưa ra viện",
        policy_id="P-001",
        patient_name="Đỗ Quốc Bảo",
        hospital="Bệnh viện Đa khoa Mẫu Đơn",
        admission_date="2026-12-20",
        discharge_date=None,
        diagnosis="Sốt xuất huyết Dengue",
        items=[
            ("Tiền giường tạm tính", 900_000),
            ("Giường dịch vụ theo yêu cầu", 1_500_000),
            ("Xét nghiệm máu", 820_000),
            ("Dịch truyền", 640_000),
        ],
        warnings=["missing_discharge_date"],
    ),
    Sample(
        name="hoso_04",
        case="Ra viện trước ngày vào",
        policy_id="P-001",
        patient_name="Vũ Thị Lan",
        hospital="Bệnh viện Đa khoa Hướng Dương",
        admission_date="2026-09-18",
        discharge_date="2026-09-11",
        diagnosis="Gãy xương cẳng tay",
        items=[
            ("Nắn chỉnh và bó bột", 2_400_000),
            ("Chụp X-quang", 360_000),
            ("Thuốc giảm đau", 420_000),
            ("Giấy tờ hành chính", 100_000),
        ],
        warnings=["discharge_before_admission"],
    ),
    Sample(
        name="hoso_05",
        case="Sinh con, 42 dòng",
        policy_id="P-002",
        patient_name="Ngô Bích Ngọc",
        hospital="Bệnh viện Phụ sản Trăng Non",
        admission_date="2026-11-20",
        discharge_date="2026-11-25",
        diagnosis="Sinh con, mổ lấy thai",
        items=childbirth_items(),
    ),
    Sample(
        name="hoso_06",
        case="Thiếu tên người bệnh",
        policy_id="P-001",
        patient_name=None,
        hospital="Bệnh viện Đa khoa Mẫu Đơn",
        admission_date="2026-08-03",
        discharge_date="2026-08-05",
        diagnosis="Viêm dạ dày cấp",
        items=[
            ("Nội soi dạ dày", 1_100_000),
            ("Tiền giường 2 ngày", 800_000),
            ("Thuốc", 960_000),
        ],
        warnings=["missing_patient_name"],
    ),
    Sample(
        name="hoso_07",
        case="Bản chụp nghiêng, mờ",
        policy_id="P-001",
        patient_name="Bùi Anh Tuấn",
        hospital="Bệnh viện Đa khoa Hướng Dương",
        admission_date="2026-07-14",
        discharge_date="2026-07-16",
        diagnosis="Sỏi thận",
        items=[
            ("Tán sỏi ngoài cơ thể", 3_200_000),
            ("Siêu âm", 250_000),
            ("Tiền giường 2 ngày", 800_000),
            ("Thuốc", 735_000),
        ],
        photo=True,
    ),
    Sample(
        name="hoso_08",
        case="BHYT trả một phần",
        policy_id="P-001",
        patient_name="Hoàng Gia Hân",
        hospital="Bệnh viện Đa khoa Mẫu Đơn",
        admission_date="2026-06-09",
        discharge_date="2026-06-15",
        diagnosis="Thoát vị đĩa đệm",
        items=[
            ("Phẫu thuật cột sống", 9_500_000),
            ("Chụp cộng hưởng từ", 2_200_000),
            ("Tiền giường 6 ngày", 1_800_000),
            ("Thuốc", 1_250_000),
        ],
        insurance_paid=9_800_000,
    ),
]


def money(amount: int) -> str:
    return f"{amount:,}".replace(",", ".")  # 10350000 -> "10.350.000"


def vn_date(iso: str | None) -> str:
    if iso is None:
        return "................"
    year, month, day = iso.split("-")
    return f"{day}/{month}/{year}"


def register_fonts() -> None:
    for regular, bold in FONTS:
        if Path(regular).is_file() and Path(bold).is_file():
            pdfmetrics.registerFont(TTFont("Body", regular))
            pdfmetrics.registerFont(TTFont("Bold", bold))
            return
    raise SystemExit("Không tìm thấy font Arial hay DejaVu để viết tiếng Việt")


def write_pdf(sample: Sample, path: Path) -> None:
    body = ParagraphStyle("body", fontName="Body", fontSize=10, leading=15)
    title = ParagraphStyle("title", fontName="Bold", fontSize=13, leading=20, alignment=1)

    rows = [["STT", "Nội dung", "Thành tiền (VND)"]]
    rows += [[str(i), text, money(amount)] for i, (text, amount) in enumerate(sample.items, 1)]
    rows.append(["", "TỔNG CỘNG", money(sample.total)])
    if sample.insurance_paid:
        rows.append(["", "Quỹ BHYT chi trả", money(sample.insurance_paid)])
        rows.append(["", "Người bệnh phải trả", money(sample.total - sample.insurance_paid)])

    # repeatRows=1: bảng sang trang mới thì in lại dòng tiêu đề.
    table = Table(rows, colWidths=[40, 300, 120], repeatRows=1)
    table.setStyle(
        [
            ("FONTNAME", (0, 0), (-1, -1), "Body"),
            ("FONTNAME", (0, 0), (-1, 0), "Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ]
    )

    story = [
        Paragraph(sample.hospital.upper(), body),
        Paragraph("BẢNG KÊ CHI PHÍ KHÁM CHỮA BỆNH", title),
        Paragraph(f"Họ tên người bệnh: {sample.patient_name or '................'}", body),
        Paragraph(f"Ngày vào viện: {vn_date(sample.admission_date)}", body),
        Paragraph(f"Ngày ra viện: {vn_date(sample.discharge_date)}", body),
        Paragraph(f"Chẩn đoán: {sample.diagnosis}", body),
        Spacer(1, 10),
        table,
        Spacer(1, 10),
        Paragraph("Tài liệu giả lập để thử phần mềm. Không phải chứng từ thật.", body),
    ]
    # invariant=1: chạy lại ra file giống hệt, git không báo thay đổi giả.
    SimpleDocTemplate(str(path), invariant=1).build(story)


def write_photo(sample: Sample, path: Path) -> None:
    # Vẽ PDF tạm, chụp trang đầu thành ảnh, rồi làm nghiêng và mờ.
    temp = path.with_suffix(".tmp.pdf")
    write_pdf(sample, temp)
    document = pypdfium2.PdfDocument(temp)
    page: Image.Image = document[0].render(scale=2).to_pil().convert("RGB")
    document.close()
    temp.unlink()
    tilted = page.rotate(2.5, expand=True, fillcolor=(200, 200, 195), resample=Image.BICUBIC)
    tilted.filter(ImageFilter.GaussianBlur(0.8)).save(path, quality=70)


def expected_data(sample: Sample) -> dict:
    # Đúng các trường mà bước trích xuất (bài 06) sẽ phải đọc ra.
    return {
        "patient_name": sample.patient_name,
        "hospital": sample.hospital,
        "admission_date": sample.admission_date,
        "discharge_date": sample.discharge_date,
        "diagnosis": sample.diagnosis,
        "total_vnd": sample.total,
        "line_items": [{"description": text, "amount_vnd": a} for text, a in sample.items],
    }


def write_json(path: Path, data: object) -> None:
    # ensure_ascii=False: giữ nguyên chữ có dấu thay vì \uXXXX.
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    # Console Windows mặc định không in được tiếng Việt, nên đổi sang UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")
    register_fonts()
    (SAMPLES / "expected").mkdir(parents=True, exist_ok=True)
    manifest = []

    for sample in SAMPLE_LIST:
        file_name = f"{sample.name}.{'jpg' if sample.photo else 'pdf'}"
        writer = write_photo if sample.photo else write_pdf
        writer(sample, SAMPLES / file_name)
        write_json(SAMPLES / "expected" / f"{sample.name}.json", expected_data(sample))
        manifest.append(
            {
                "file": file_name,
                "expected": f"expected/{sample.name}.json",
                "policy_id": sample.policy_id,
                "expected_warnings": sample.warnings,
            }
        )
        lines = sum(amount for _, amount in sample.items)
        print(
            f"{file_name:12} {len(sample.items):3} dòng  "
            f"cộng {money(lines):>11}  in {money(sample.total):>11}  {sample.case}"
        )

    write_json(SAMPLES / "manifest.json", manifest)


if __name__ == "__main__":
    main()
