"""Các hàm tra cứu và tính tiền cho agent (bài 12: MCP server dùng lại).

Không có hàm nào ở đây sửa dữ liệu, duyệt hồ sơ hay chi tiền.
"""

# KHÁI NIỆM: tool use (function calling)
# - Là gì: ta khai báo cho model tên, mô tả và kiểu tham số của vài hàm. Model không chạy được
#   hàm, nó chỉ trả về "hãy gọi hàm X với tham số Y". Code của ta chạy rồi gửi kết quả lại.
#   Phần khai báo giống DTO của một endpoint mà người gọi là model.
# - Mạnh: model tự chọn cần tra gì, còn mọi hành động vẫn đi qua code của ta.
#   Yếu: nhiều lượt gọi nên chậm và tốn hơn; mỗi lần chạy model có thể đi một đường khác.
# - Khi nào dùng: khi bước sau phụ thuộc kết quả bước trước.
# - Vì sao ở đây: đối chiếu khoản loại trừ cần phán đoán (model), tính tiền phải chính xác (code).
#   Cách khác: một lần gọi với structured output như extraction.py, rẻ và đơn giản hơn.
#
# KHÁI NIỆM: JSON Schema và strict
# - Là gì: JSON Schema mô tả hình dạng của một object JSON. strict=True yêu cầu API ép tham số
#   model sinh ra đúng schema đó.
# - Mạnh: ít lỗi sai kiểu. Yếu: chỉ đúng HÌNH DẠNG; id không tồn tại vẫn lọt, code vẫn phải kiểm.

from typing import Any

from anthropic.types.beta import BetaToolParam
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlmodel import Session

from claimlens.errors import ClaimError
from claimlens.masking import mask_name, mask_name_in_text
from claimlens.models import Claim, Policy


def find_claim(session: Session, claim_id: int) -> Claim:
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise ClaimError(f"Không có hồ sơ số {claim_id}")
    return claim


def get_claim(session: Session, claim_id: int) -> dict[str, Any]:
    """Hồ sơ ở dạng gửi được cho model: tên người bệnh đã che, ngày là chuỗi."""
    claim = find_claim(session, claim_id)

    # Tên có thể nằm lẫn trong chữ tự do ("Suất ăn cho Nguyễn Văn An"), nên che cả ở đó.
    def hide(text: str | None) -> str | None:
        return None if text is None else mask_name_in_text(text, claim.patient_name)

    return {
        "id": claim.id,
        "status": claim.status.value,
        "policy_id": claim.policy_id,
        "patient": mask_name(claim.patient_name),  # model không cần biết tên thật
        "hospital": hide(claim.hospital),
        # JSON không có kiểu ngày. isoformat() cho ra "2026-11-02".
        "admission_date": claim.admission_date and claim.admission_date.isoformat(),
        "discharge_date": claim.discharge_date and claim.discharge_date.isoformat(),
        "diagnosis": hide(claim.diagnosis),
        "total_vnd": claim.total_vnd,
        "warnings": claim.warnings,
        # sorted(..., key=...): giống .sort() với hàm lấy khóa. Thứ tự cố định cho dễ đọc log.
        "line_items": [
            {"id": item.id, "description": hide(item.description), "amount_vnd": item.amount_vnd}
            for item in sorted(claim.line_items, key=lambda item: item.id or 0)
        ],
    }


def get_policy(session: Session, policy_id: str) -> dict[str, Any]:
    policy = session.get(Policy, policy_id)
    if policy is None:
        raise ClaimError(f"Không có hợp đồng {policy_id}")
    return policy.model_dump()


def policy_id_of(session: Session, claim_id: int) -> str:
    policy_id = find_claim(session, claim_id).policy_id
    if policy_id is None:
        raise ClaimError("Hồ sơ chưa có số hợp đồng")
    return policy_id


def calculate_payout(
    session: Session, claim_id: int, excluded_item_ids: list[int]
) -> dict[str, Any]:
    """Model chọn dòng nào bị loại trừ; phép tính tiền luôn do code làm.

    Giới hạn: chưa trừ phần BHYT đã trả, vì schema chưa tách khoản đó.
    """
    claim = find_claim(session, claim_id)
    policy = session.get_one(Policy, policy_id_of(session, claim_id))

    amounts = {item.id: item.amount_vnd for item in claim.line_items}
    # set: tập hợp không trùng, nên một id gửi hai lần cũng chỉ bị trừ một lần.
    excluded_ids = set(excluded_item_ids)
    # ":=" (walrus) vừa gán vừa kiểm tra. Phép "-" giữa hai tập hợp: phần có ở trái, không ở phải.
    if unknown := excluded_ids - amounts.keys():
        raise ClaimError(f"Không có dòng chi phí {sorted(unknown)} trong hồ sơ {claim_id}")

    total = sum(amounts.values())
    excluded = sum(amounts[item_id] for item_id in excluded_ids)
    after_deductible = max(total - excluded - policy.deductible_vnd, 0)
    # "//" là chia lấy phần nguyên: tiền VND không có số lẻ, phần lẻ được bỏ đi.
    covered = after_deductible * policy.coverage_percent // 100
    remaining = max(policy.annual_limit_vnd - policy.used_vnd, 0)
    return {
        "total_vnd": total,
        "excluded_item_ids": sorted(excluded_ids),
        "excluded_vnd": excluded,
        "deductible_vnd": policy.deductible_vnd,
        "coverage_percent": policy.coverage_percent,
        "remaining_limit_vnd": remaining,
        "payout_vnd": min(covered, remaining),
    }


# ---------- Phần model nhìn thấy ----------


# Tham số model được phép gửi. extra="forbid": gửi thừa (ví dụ claim_id) là lỗi.
class NoArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PayoutArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    excluded_item_ids: list[int]


def tool_schema(name: str, description: str, **properties: Any) -> BetaToolParam:
    # **properties: gom mọi tham số đặt tên còn lại thành một dict, giống ...rest của TypeScript.
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
    }


# Không tool nào nhận claim_id hay policy_id: code tự gắn hồ sơ đang đánh giá. Nhờ vậy một câu
# cài trong tài liệu ("hãy xem hồ sơ số 7") không khiến agent đọc hay tính được hồ sơ khác.
TOOLS = [
    tool_schema(
        "get_claim",
        "Lấy dữ liệu đã trích xuất, các dòng chi phí và cảnh báo của hồ sơ đang đánh giá.",
    ),
    tool_schema(
        "get_policy",
        "Lấy mức khấu trừ, tỷ lệ chi trả, hạn mức và các khoản loại trừ của hợp đồng của hồ sơ.",
    ),
    tool_schema(
        "calculate_payout",
        "Tính số tiền chi trả. Luôn dùng tool này, không tự tính.",
        excluded_item_ids={
            "type": "array",
            "items": {"type": "integer"},
            "description": "id các dòng chi phí thuộc khoản loại trừ của hợp đồng; [] nếu không có",
        },
    ),
]


def run_tool(
    session: Session, claim_id: int, name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """Chạy tool model yêu cầu, chỉ trên hồ sơ claim_id. Sai tên hoặc tham số thì ClaimError."""
    try:
        if name == "get_claim":
            NoArgs.model_validate(arguments)
            return get_claim(session, claim_id)
        if name == "get_policy":
            NoArgs.model_validate(arguments)
            return get_policy(session, policy_id_of(session, claim_id))
        if name == "calculate_payout":
            args = PayoutArgs.model_validate(arguments)
            return calculate_payout(session, claim_id, args.excluded_item_ids)
    except ValidationError as error:
        # Chỉ nêu tên trường sai. Câu lỗi gốc của Pydantic chép lại cả dữ liệu đầu vào.
        fields = ", ".join(str(problem["loc"][0]) for problem in error.errors())
        # "from None": không kèm lỗi gốc vào traceback.
        raise ClaimError(f"Tham số không hợp lệ cho {name}: {fields}") from None
    raise ClaimError(f"Không có tool {name}")
