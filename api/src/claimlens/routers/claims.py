# KHÁI NIỆM: nhận và trả file
# - UploadFile: file client gửi lên dạng multipart, giống FileInterceptor (multer) của NestJS.
#   Mạnh: file lớn không chiếm hết RAM. Yếu: tên và content_type do client khai, không tin được.
# - FileResponse: gửi file trên đĩa về, giống StreamableFile. Mạnh: không nạp cả file vào RAM.
#   Yếu: chỉ dùng cho file trên máy chủ; lưu ở S3 thì phải làm cách khác.
# - "Magic bytes": vài byte đầu cho biết loại file thật, nên được kiểm tra thêm.
#
# KHÁI NIỆM: cập nhật một phần (PATCH)
# - Là gì: model_dump(exclude_unset=True) chỉ lấy trường client thật sự gửi.
# - Mạnh: phân biệt "không gửi" (giữ nguyên) với "gửi null" (xóa giá trị). Yếu: mọi trường trong
#   schema phải tùy chọn. Dùng khi sửa vài trường; thay cả object thì dùng PUT.
# - Vì sao ở đây: người duyệt thường chỉ sửa một, hai trường AI đọc sai.
#
# KHÁI NIỆM: transaction và audit log
# - Transaction: mọi thay đổi trước một commit() cùng được ghi, hoặc không ghi gì.
#   Mạnh: dữ liệu không lệch. Yếu: mở lâu thì giữ khóa, người khác phải chờ.
# - Audit log: ghi ai đổi gì, từ đâu sang đâu. Mạnh: truy vết được. Yếu: tốn chỗ, có thể chứa
#   dữ liệu cá nhân nên tên người bệnh được che. Cách khác: trigger trong database (khó test).
# - Vì sao ở đây: không được có chuyện hồ sơ đã sửa mà không có dấu vết.

import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import col, select

from claimlens.deps import SessionDep, SettingsDep
from claimlens.masking import mask_name
from claimlens.models import (
    AuditLog,
    Claim,
    ClaimDetail,
    ClaimRead,
    ClaimStatus,
    ClaimUpdate,
    Policy,
)

router = APIRouter(prefix="/claims", tags=["claims"])

MAX_BYTES = 10 * 1024 * 1024  # 10 MB
# content type client khai -> (đuôi file, các byte đầu của loại file đó)
ALLOWED = {
    "application/pdf": (".pdf", b"%PDF"),
    "image/jpeg": (".jpg", b"\xff\xd8\xff"),
    "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
}

# Hồ sơ đã quyết định, hoặc đang được AI đọc, thì không cho sửa.
LOCKED = {ClaimStatus.EXTRACTING, ClaimStatus.APPROVED, ClaimStatus.REJECTED}


@router.post("", status_code=201, response_model=ClaimRead)
def upload_claim(
    file: UploadFile,
    session: SessionDep,
    settings: SettingsDep,
    policy_id: Annotated[str | None, Form()] = None,
):
    if policy_id is not None and session.get(Policy, policy_id) is None:
        raise HTTPException(400, f"Không có hợp đồng {policy_id}")

    # content_type chỉ là lời client khai, nên phải kiểm tra cả nội dung.
    media_type = file.content_type or ""
    if media_type not in ALLOWED:
        raise HTTPException(400, "Chỉ nhận PDF, JPEG hoặc PNG")
    suffix, magic = ALLOWED[media_type]

    # Đọc dư 1 byte là đủ biết file có quá cỡ, không cần đọc hết một file khổng lồ.
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File vượt quá 10 MB")
    if not data.startswith(magic):
        raise HTTPException(400, "Nội dung file không khớp với loại đã khai")

    # Tên file trên đĩa do server đặt (uuid4: chuỗi ngẫu nhiên). Tên của client có thể là
    # "../../x", nên chỉ lưu để tham khảo.
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored = upload_dir / f"{uuid.uuid4().hex}{suffix}"
    stored.write_bytes(data)

    claim = Claim(
        policy_id=policy_id,
        file_path=str(stored),
        original_name=file.filename or "",
        media_type=media_type,
    )
    session.add(claim)
    session.commit()
    session.refresh(claim)  # đọc lại để lấy id do database sinh ra
    return claim


@router.get("", response_model=list[ClaimRead])
def list_claims(session: SessionDep):
    # col() giúp mypy hiểu Claim.id là cột nên có .desc(). Sắp hồ sơ mới nhất lên đầu.
    return session.exec(select(Claim).order_by(col(Claim.id).desc())).all()


@router.get("/{claim_id}", response_model=ClaimDetail)
def get_claim(claim_id: int, session: SessionDep):
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    return claim


@router.get("/{claim_id}/file", response_class=FileResponse)
def get_claim_file(claim_id: int, session: SessionDep):
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    path = Path(claim.file_path)
    if not path.is_file():  # còn dòng trong database nhưng file đã mất khỏi đĩa
        raise HTTPException(404, "Không tìm thấy file của hồ sơ")
    # Không gửi tên file: tên gốc của client có thể chứa tên người bệnh.
    return FileResponse(path, media_type=claim.media_type)


@router.patch("/{claim_id}", response_model=ClaimDetail)
def update_claim(claim_id: int, body: ClaimUpdate, session: SessionDep):
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    if claim.status in LOCKED:
        raise HTTPException(409, "Không thể sửa hồ sơ ở trạng thái này")  # 409: xung đột

    # Chỉ những trường client gửi và có giá trị khác giá trị đang lưu.
    sent = body.model_dump(exclude_unset=True)
    updates = {name: value for name, value in sent.items() if getattr(claim, name) != value}
    if not updates:
        return claim  # không đổi gì thì không ghi audit log

    # Phải tạo log TRƯỚC khi sửa claim, nếu không sẽ mất giá trị cũ.
    log = AuditLog(
        claim_id=claim_id,
        action="edit",
        actor="reviewer",  # tạm thời; bài 09 thay bằng người đăng nhập thật
        changes={
            name: describe_change(name, getattr(claim, name), updates[name]) for name in updates
        },
    )
    claim.sqlmodel_update(updates)  # chép các giá trị mới vào object
    session.add(claim)
    session.add(log)
    session.commit()  # một transaction: sửa hồ sơ và ghi log cùng thành công hoặc cùng không
    session.refresh(claim)
    return claim


def describe_change(name: str, old: object, new: object) -> list[str | None]:
    """Trả về [giá trị cũ, giá trị mới] ở dạng lưu được vào cột JSON."""
    if name == "patient_name":
        return [mask_name(as_text(old)), mask_name(as_text(new))]
    return [as_text(old), as_text(new)]


def as_text(value: object) -> str | None:
    # JSON không có kiểu ngày, nên đổi sang chuỗi. None giữ nguyên để thành null.
    return None if value is None else str(value)
