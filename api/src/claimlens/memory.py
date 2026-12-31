"""Ghi chú của người duyệt về các hồ sơ trước của cùng bệnh viện. Chỉ đọc."""

# KHÁI NIỆM: memory của agent
# - Là gì: thông tin agent mang từ lần chạy trước sang lần sau. Model KHÔNG tự nhớ gì: code lưu vào
#   database rồi đưa lại. Giống lưu state ở server thay vì trong useState.
# - Mạnh: agent dùng được kinh nghiệm của người duyệt. Yếu: một ghi chú sai hoặc cài lệnh sẽ ảnh
#   hưởng tới mọi hồ sơ sau, nên ghi chú chỉ là dữ liệu tham khảo và phải nêu được nguồn.
# - Khi nào dùng: điều lặp lại giữa các lần chạy mà không tài liệu nào khác nói tới.
# - Vì sao ở đây: hợp đồng không nói bệnh viện nào hay in thiếu gì. Cách khác: bảng thông tin bệnh
#   viện do người nhập tay (chắc chắn hơn, thêm việc), hoặc tóm tắt ghi chú cũ bằng model (cần khi
#   có hàng chục ghi chú, nhưng mất số hồ sơ nguồn).

import unicodedata
from typing import Any

from sqlmodel import Session, col, select

from claimlens.masking import fold, mask_name_in_text
from claimlens.models import AuditLog, Claim

RECENT = 5  # chỉ đưa vài ghi chú mới nhất, để prompt luôn ngắn


def recall_notes(session: Session, claim: Claim) -> dict[str, Any]:
    """Các ghi chú mới nhất, kèm số hồ sơ nguồn để agent trích lại được."""
    notes: list[dict[str, Any]] = []
    if not claim.hospital:
        return {"notes": notes}

    # Ghi chú nằm trong audit log của lần quyết định; tên bệnh viện nằm ở hồ sơ, nên phải JOIN.
    statement = (
        select(AuditLog, Claim)
        .join(Claim, col(Claim.id) == col(AuditLog.claim_id))
        .where(AuditLog.action == "decision", Claim.id != claim.id)
        .order_by(col(AuditLog.id).desc())
    )
    wanted = hospital_key(claim.hospital)
    # So tên bằng Python nên phải duyệt qua các quyết định cũ. Đủ nhanh với vài nghìn hồ sơ; nhiều
    # hơn thì lưu sẵn hospital_key thành một cột có index.
    for log, source in session.exec(statement):
        note = log.changes.get("note", [None, None])[1]  # [giá trị cũ, giá trị mới]
        if not note or not source.hospital or hospital_key(source.hospital) != wanted:
            continue
        notes.append(
            {
                "claim_id": source.id,
                "decision": source.status.value,
                "date": log.at.date().isoformat(),
                # Che theo tên người bệnh của hồ sơ NGUỒN, không phải hồ sơ đang xét.
                "note": mask_name_in_text(note, source.patient_name),
            }
        )
        if len(notes) == RECENT:
            break
    return {"notes": notes}


def hospital_key(name: str) -> str:
    """Để "BỆNH VIỆN  A" và "Bệnh viện A" là một. Giới hạn: hai tên chỉ khác dấu cũng thành một."""
    return " ".join(fold(unicodedata.normalize("NFC", name)).split())
