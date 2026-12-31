# KHÁI NIỆM: BackgroundTasks và mã 202
# - Là gì: việc FastAPI chạy SAU khi đã trả response. 202 Accepted nghĩa là "đã nhận, đang làm".
#   Gần giống gọi một async function mà không await trong NestJS.
# - Mạnh: client không phải chờ Claude vài giây; không cần cài thêm gì. Yếu: server tắt giữa chừng
#   là mất việc, hồ sơ kẹt ở "extracting"; không tự thử lại.
# - Khi nào dùng: việc ngắn, mất cũng làm lại được. Việc quan trọng dùng hàng đợi (Celery, giống
#   BullMQ) có lưu việc và thử lại.
# - Vì sao ở đây: dự án học, chạy một máy.
#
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
# KHÁI NIỆM: khóa dòng (with_for_update=True)
# - Là gì: SELECT ... FOR UPDATE. Request khác muốn khóa cùng dòng phải chờ transaction này xong.
# - Mạnh: hai request duyệt cùng lúc không thể cùng thành công. Yếu: request sau phải chờ;
#   khóa nhiều dòng sai thứ tự có thể gây deadlock.
# - Khi nào dùng: đọc một giá trị rồi dựa vào đó để ghi.
# - Vì sao ở đây: không khóa thì cả hai cùng thấy "needs_review". Cách khác: cột version.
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

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import col, func, select

from claimlens.agent import assess_claim
from claimlens.auth import ReviewerDep, require_reviewer
from claimlens.deps import AIDep, EmbedderDep, SessionDep, SettingsDep
from claimlens.errors import ClaimError, StaleClaimError
from claimlens.extraction import process_claim
from claimlens.masking import mask_name, mask_name_in_text
from claimlens.models import (
    AuditLog,
    Claim,
    ClaimDetail,
    ClaimPage,
    ClaimRead,
    ClaimStatus,
    ClaimUpdate,
    DecisionIn,
    DecisionRead,
    Policy,
    ProposalRead,
)
from claimlens.rules import check_claim

# dependencies=[...] ở router: MỌI route trong file đều phải có key, kể cả route thêm sau này,
# nên không thể quên. Giống @UseGuards() đặt trên cả controller.
router = APIRouter(prefix="/claims", tags=["claims"], dependencies=[Depends(require_reviewer)])

MAX_BYTES = 10 * 1024 * 1024  # 10 MB
# content type client khai -> (đuôi file, các byte đầu của loại file đó)
ALLOWED = {
    "application/pdf": (".pdf", b"%PDF"),
    "image/jpeg": (".jpg", b"\xff\xd8\xff"),
    "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
}

# Hồ sơ đã quyết định, hoặc đang được AI đọc, thì không cho sửa.
LOCKED = {ClaimStatus.EXTRACTING, ClaimStatus.APPROVED, ClaimStatus.REJECTED}


@router.post("", status_code=202, response_model=ClaimRead)
def upload_claim(
    file: UploadFile,
    session: SessionDep,
    settings: SettingsDep,
    ai: AIDep,
    background: BackgroundTasks,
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

    assert claim.id is not None  # đã lưu nên chắc chắn có id (cho mypy)
    # Chỉ xếp lịch ở đây; process_claim chạy sau khi response đã gửi đi.
    # get_bind(): đưa cho việc nền cùng database với request này.
    background.add_task(process_claim, claim.id, session.get_bind(), ai, settings)
    return claim


@router.get("", response_model=ClaimPage)
def list_claims(
    session: SessionDep,
    status: ClaimStatus | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,  # le=100: không cho xin cả bảng
):
    # Đếm theo trạng thái bằng MỘT câu GROUP BY, không tải các hồ sơ về.
    grouped = session.exec(select(Claim.status, func.count()).group_by(col(Claim.status))).all()
    counts = {name: count for name, count in grouped}

    # col() giúp mypy hiểu Claim.id là cột nên có .desc(). Sắp hồ sơ mới nhất lên đầu.
    statement = select(Claim).order_by(col(Claim.id).desc())
    if status:
        statement = statement.where(Claim.status == status)
    items = session.exec(statement.offset((page - 1) * page_size).limit(page_size)).all()

    total = counts.get(status, 0) if status else sum(counts.values())
    return {"items": items, "total": total, "counts": counts}


@router.get("/{claim_id}", response_model=ClaimDetail)
def get_claim(claim_id: int, session: SessionDep):
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    return detail_of(claim, session)


def detail_of(claim: Claim, session: SessionDep) -> ClaimDetail:
    """Hồ sơ kèm quyết định và đề xuất của agent (nằm ở audit log, không nằm ở bảng claim).

    Route nào trả ClaimDetail cũng phải đi qua đây, nếu không giao diện sẽ mất hai phần đó.
    """
    detail = ClaimDetail.model_validate(claim)
    log = session.exec(
        select(AuditLog).where(AuditLog.claim_id == claim.id, AuditLog.action == "decision")
    ).first()  # mỗi hồ sơ chỉ được quyết định một lần
    if log:
        note = log.changes.get("note", [None, None])[1]  # [giá trị cũ, giá trị mới]
        if note is not None:
            # Che lại khi đọc: ghi chú cũ được lưu lúc hàm che tên còn bỏ sót nhiều cách viết.
            note = mask_name_in_text(note, claim.patient_name)
        detail.decision = DecisionRead(actor=log.actor, at=log.at, note=note)
    detail.proposal = latest_proposal(claim, session)
    return detail


def latest_proposal(claim: Claim, session: SessionDep) -> ProposalRead | None:
    log = session.exec(
        select(AuditLog)
        .where(AuditLog.claim_id == claim.id, AuditLog.action == "ai_proposal")
        .order_by(col(AuditLog.id).desc())
    ).first()
    if log is None:
        return None
    # Quyết định cũng làm version tăng 1 nhưng không đổi dữ liệu, nên phải trừ ra.
    decided = claim.status in (ClaimStatus.APPROVED, ClaimStatus.REJECTED)
    data_version = claim.version - 1 if decided else claim.version
    # "|" gộp dict. Trường thừa trong log (model, số token...) được Pydantic bỏ qua.
    proposal = ProposalRead.model_validate(
        log.changes | {"at": log.at, "outdated": log.changes["version"] != data_version}
    )
    # Che lại khi đọc: tên người bệnh có thể được sửa sau lúc đề xuất được ghi.
    proposal.reason = mask_name_in_text(proposal.reason, claim.patient_name)
    return proposal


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
def update_claim(claim_id: int, body: ClaimUpdate, session: SessionDep, reviewer: ReviewerDep):
    # reviewer: tên người đang gọi. FastAPI chỉ chạy require_reviewer một lần cho mỗi request.
    # Khóa dòng để không sửa được hồ sơ đang được duyệt ở request khác.
    claim = session.get(Claim, claim_id, with_for_update=True)
    if claim is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    if claim.status in LOCKED:
        raise HTTPException(409, "Không thể sửa hồ sơ ở trạng thái này")  # 409: xung đột
    check_version(claim, body.version)

    # Chỉ những trường client gửi và có giá trị khác giá trị đang lưu.
    sent = body.model_dump(exclude_unset=True, exclude={"version"})
    updates = {name: value for name, value in sent.items() if getattr(claim, name) != value}
    if not updates:
        return detail_of(claim, session)  # không đổi gì thì không ghi audit log

    # AI không đọc được nhưng người duyệt đã nhập tay: từ đây xử lý như hồ sơ bình thường.
    # Đây không phải là quyết định; duyệt hay từ chối vẫn phải qua route decision.
    if claim.status == ClaimStatus.FAILED:
        updates["status"] = ClaimStatus.NEEDS_REVIEW

    # Phải tạo log TRƯỚC khi sửa claim, nếu không sẽ mất giá trị cũ.
    log = AuditLog(
        claim_id=claim_id,
        action="edit",
        actor=reviewer,
        changes={
            name: describe_change(name, getattr(claim, name), updates[name]) for name in updates
        },
    )
    claim.sqlmodel_update(updates)  # chép các giá trị mới vào object
    claim.version += 1
    claim.warnings = check_claim(claim)  # tính lại: sửa đúng thì cảnh báo tự mất
    session.add(claim)
    session.add(log)
    session.commit()  # một transaction: sửa hồ sơ và ghi log cùng thành công hoặc cùng không
    session.refresh(claim)
    return detail_of(claim, session)


def check_version(claim: Claim, seen: int) -> None:
    """Từ chối nếu hồ sơ đã đổi từ lúc người duyệt đọc nó (seen: version họ đang nhìn thấy).

    Gọi khi dòng đã được khóa: nếu không, hai request cùng lúc có thể cùng qua được bước này.
    """
    if claim.version != seen:
        raise HTTPException(409, "Hồ sơ vừa thay đổi. Hãy xem lại rồi thực hiện lần nữa.")


def describe_change(name: str, old: object, new: object) -> list[str | None]:
    """Trả về [giá trị cũ, giá trị mới] ở dạng lưu được vào cột JSON."""
    if name == "patient_name":
        return [mask_name(as_text(old)), mask_name(as_text(new))]
    return [as_text(old), as_text(new)]


def as_text(value: object) -> str | None:
    # JSON không có kiểu ngày, nên đổi sang chuỗi. None giữ nguyên để thành null.
    return None if value is None else str(value)


# Route thường (def, không async): FastAPI chạy nó ở một thread riêng, nên chờ Claude vài giây
# không làm các request khác đứng lại.
@router.post("/{claim_id}/assess", response_model=ClaimDetail)
def assess(
    claim_id: int, session: SessionDep, settings: SettingsDep, ai: AIDep, embedder: EmbedderDep
):
    """Chạy agent và ghi đề xuất. Không đổi trạng thái hay dữ liệu của hồ sơ."""
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    if claim.status != ClaimStatus.NEEDS_REVIEW:
        raise HTTPException(409, "Hồ sơ không ở trạng thái chờ duyệt")
    try:
        assess_claim(session, ai, embedder, settings, claim_id)
    except StaleClaimError as error:  # bắt lớp con trước lớp cha
        raise HTTPException(409, str(error)) from None
    except ClaimError as error:  # agent không đi tới được đề xuất
        raise HTTPException(502, str(error)) from None
    session.refresh(claim)
    return detail_of(claim, session)


@router.post("/{claim_id}/decision", response_model=ClaimDetail)
def decide_claim(claim_id: int, body: DecisionIn, session: SessionDep, reviewer: ReviewerDep):
    # Đây là đường DUY NHẤT đổi quyết định của hồ sơ. Không tool nào của AI được gọi.
    claim = session.get(Claim, claim_id, with_for_update=True)
    if claim is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    # Chỉ hồ sơ đang chờ duyệt. Duyệt lần hai rơi vào đây và nhận 409.
    if claim.status != ClaimStatus.NEEDS_REVIEW:
        raise HTTPException(409, "Hồ sơ không ở trạng thái chờ duyệt")
    check_version(claim, body.version)  # không để ai duyệt con số họ chưa nhìn thấy

    old_status = claim.status
    claim.version += 1
    claim.status = ClaimStatus(body.decision)  # đổi chuỗi "approved" thành giá trị của enum

    # [giá trị cũ, giá trị mới], cùng định dạng với log của PATCH.
    changes: dict[str, list[str | None]] = {"status": [old_status, claim.status]}
    if body.note is not None:
        # note là chữ tự do nên có thể chứa tên người bệnh.
        changes["note"] = [None, mask_name_in_text(body.note, claim.patient_name)]

    session.add(claim)
    session.add(AuditLog(claim_id=claim_id, action="decision", actor=reviewer, changes=changes))
    session.commit()  # một transaction: đổi trạng thái và ghi log cùng được hoặc cùng không
    session.refresh(claim)
    return detail_of(claim, session)
