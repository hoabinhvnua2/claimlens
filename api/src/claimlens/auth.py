# KHÁI NIỆM: xác thực bằng API key
# - Là gì: client gửi một chuỗi bí mật trong header x-api-key; server tra ra đó là ai.
#   Việc của file này giống một Guard trong NestJS.
# - Mạnh: rất đơn giản, hợp cho máy gọi máy. Yếu: ai có key là thành người đó; không tự hết hạn;
#   không phân quyền; phải gửi qua HTTPS.
# - Khi nào dùng: công cụ nội bộ, demo, gọi giữa các service.
# - Vì sao ở đây: đủ để biết "ai làm gì". Hệ thống thật dùng đăng nhập qua OIDC/SSO, token ngắn
#   hạn và phân quyền.
#
# KHÁI NIỆM: secrets.compare_digest
# - Là gì: so hai chuỗi với thời gian không phụ thuộc chỗ khác nhau.
# - Vì sao: "==" dừng ở ký tự sai đầu tiên; đo thời gian trả lời nhiều lần có thể đoán dần ra key
#   (timing attack). Dùng nó mỗi khi so một chuỗi bí mật.

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader

from claimlens.deps import SettingsDep

# APIKeyHeader đọc header và làm /docs hiện nút "Authorize".
# auto_error=False: thiếu header thì đưa None, để mình tự trả cùng một lỗi 401 cho mọi trường hợp.
api_key_header = APIKeyHeader(name="x-api-key", auto_error=False)


def require_reviewer(
    settings: SettingsDep,
    key: Annotated[str | None, Depends(api_key_header)],
) -> str:
    """Trả về tên người duyệt, hoặc 401 (chưa xác thực)."""
    if key:
        for known_key, name in settings.reviewer_keys.items():
            # encode(): compare_digest chỉ nhận chuỗi có dấu khi ở dạng bytes.
            if secrets.compare_digest(key.encode(), known_key.encode()):
                return name
    # Không nói "key sai" hay "thiếu key": càng ít thông tin cho kẻ dò càng tốt.
    raise HTTPException(401, "Cần API key hợp lệ")


ReviewerDep = Annotated[str, Depends(require_reviewer)]
