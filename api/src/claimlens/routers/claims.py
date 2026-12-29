import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import col, select

from claimlens.deps import SessionDep, SettingsDep
from claimlens.models import Claim, ClaimDetail, ClaimRead, Policy

router = APIRouter(prefix="/claims", tags=["claims"])

MAX_BYTES = 10 * 1024 * 1024  # 10 MB
# Declared content type -> (file suffix, first bytes of such a file)
ALLOWED = {
    "application/pdf": (".pdf", b"%PDF"),
    "image/jpeg": (".jpg", b"\xff\xd8\xff"),
    "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
}


@router.post("", status_code=201, response_model=ClaimRead)
def upload_claim(
    file: UploadFile,
    session: SessionDep,
    settings: SettingsDep,
    policy_id: Annotated[str | None, Form()] = None,
):
    if policy_id is not None and session.get(Policy, policy_id) is None:
        raise HTTPException(400, f"Không có hợp đồng {policy_id}")

    # content_type is only what the client claims, so the bytes are checked too.
    media_type = file.content_type or ""
    if media_type not in ALLOWED:
        raise HTTPException(400, "Chỉ nhận PDF, JPEG hoặc PNG")
    suffix, magic = ALLOWED[media_type]

    data = file.file.read(MAX_BYTES + 1)  # one byte over the limit is enough to know
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File vượt quá 10 MB")
    if not data.startswith(magic):
        raise HTTPException(400, "Nội dung file không khớp với loại đã khai")

    # The name on disk is ours. The client's name is kept only as information.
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
    session.refresh(claim)  # load the id the database generated
    return claim


@router.get("", response_model=list[ClaimRead])
def list_claims(session: SessionDep):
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
    if not path.is_file():  # the row exists but the file was removed from disk
        raise HTTPException(404, "Không tìm thấy file của hồ sơ")
    # No filename: the client's original name may contain the patient's name.
    return FileResponse(path, media_type=claim.media_type)
