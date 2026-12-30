# KHÁI NIỆM: dependency injection với Depends
# - Là gì: route khai báo thứ nó cần, FastAPI tự gọi hàm tạo ra và truyền vào. Giống inject
#   provider trong NestJS, nhưng chỉ dùng hàm, không cần class hay module.
# - Mạnh: route không tự tạo tài nguyên; test thay được bằng bản giả. Yếu: luồng chạy bị "ẩn".
# - Khi nào dùng: session, cấu hình, người đang đăng nhập.
# - Vì sao ở đây: test đổi database và thư mục upload mà không sửa route.
#
# KHÁI NIỆM: Annotated
# - Là gì: gắn thêm thông tin vào một kiểu. Annotated[Session, Depends(f)] nghĩa là
#   "kiểu là Session, lấy bằng f". Giống decorator @Inject() đặt trên tham số.
# - Mạnh: đặt tên một lần, dùng lại nhiều nơi. Yếu: cú pháp lạ.
# - Vì sao ở đây: route chỉ cần viết "session: SessionDep".

from typing import Annotated

from anthropic import Anthropic
from fastapi import Depends
from sqlmodel import Session

from claimlens.ai import get_ai
from claimlens.config import Settings, get_settings
from claimlens.db import get_session
from claimlens.embeddings import Embedder, get_embedder

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
AIDep = Annotated[Anthropic, Depends(get_ai)]
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
