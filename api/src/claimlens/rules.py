# KHÁI NIỆM: hàm thuần (pure function)
# - Là gì: kết quả chỉ phụ thuộc tham số, không đọc/ghi database, không gọi mạng.
# - Mạnh: test cực dễ, chạy lại luôn ra cùng kết quả. Yếu: người gọi phải tự lo việc lưu.
# - Khi nào dùng: mọi luật nghiệp vụ và tính toán.
# - Vì sao ở đây: phát hiện hồ sơ sai phải chắc chắn, nên giao cho code chứ không hỏi model.
#   LLM làm việc "đọc"; code làm việc "kiểm tra" và "tính".

from dataclasses import dataclass

from claimlens.models import Claim
from claimlens.schemas import ClaimData

# Trường bắt buộc -> tên tiếng Việt để hiện cho người duyệt.
REQUIRED = {
    "patient_name": "tên người bệnh",
    "hospital": "tên bệnh viện",
    "admission_date": "ngày vào viện",
    "discharge_date": "ngày ra viện",
    "diagnosis": "chẩn đoán",
    "total_vnd": "tổng chi phí",
}


# frozen=True: tạo xong không sửa được, giống readonly của TypeScript.
@dataclass(frozen=True)
class Problem:
    code: str  # cho máy: test và eval so theo mã, đổi câu chữ không làm hỏng
    message: str  # cho người duyệt đọc


def money(amount: int) -> str:
    # f"{n:,}" cho ra 6,800,000; tiếng Việt dùng dấu chấm.
    return f"{amount:,}".replace(",", ".") + "đ"


def find_problems(claim: Claim | ClaimData) -> list[Problem]:
    """Nhận dữ liệu vừa trích xuất (ClaimData) hoặc hồ sơ trong database (Claim).

    Câu cảnh báo không được chứa tên người bệnh, vì nó được trả ra API.
    """
    problems = [
        Problem(f"missing_{field}", f"Thiếu {label}")
        for field, label in REQUIRED.items()
        if getattr(claim, field) in (None, "")
    ]

    amounts = [item.amount_vnd for item in claim.line_items if item.amount_vnd is not None]
    if not amounts:
        problems.append(Problem("missing_line_items", "Không có dòng chi phí nào"))
    elif claim.total_vnd is not None and claim.total_vnd != sum(amounts):
        message = f"Tổng ghi trên giấy {money(claim.total_vnd)} khác tổng các dòng "
        problems.append(Problem("total_mismatch", message + money(sum(amounts))))

    admitted, discharged = claim.admission_date, claim.discharge_date
    if admitted and discharged and discharged < admitted:
        problems.append(Problem("discharge_before_admission", "Ngày ra viện trước ngày vào viện"))
    return problems


def check_claim(claim: Claim | ClaimData) -> list[str]:
    return [problem.message for problem in find_problems(claim)]
