"""Ghi số liệu của mỗi lần gọi model vào bảng model_call: token, thời gian, lỗi."""

# KHÁI NIỆM: usage log (nhật ký gọi model)
# - Là gì: mỗi lần gọi dịch vụ AI ghi một dòng số liệu, giống một Interceptor đo thời gian của
#   NestJS nhưng ghi vào bảng.
# - Mạnh: hỏi được bằng SQL "tốn ở đâu, chậm ở đâu", kể cả lần gọi lỗi. Yếu: thêm một lần ghi
#   database sau mỗi lần gọi; bảng lớn dần.
# - Khi nào dùng: lời gọi tốn tiền hoặc chậm.
# - Vì sao ở đây: audit_log trả lời "ai đã làm gì" và chỉ có số liệu khi thành công. Cách khác:
#   dịch vụ như Langfuse, nhiều tính năng hơn nhưng phải gửi dữ liệu ra ngoài.
#
# Luật: bảng này chỉ có SỐ LIỆU. Không lưu prompt, câu trả lời, câu tìm hay nội dung lỗi, vì
# chúng có thể chứa tên người bệnh.

import hashlib
import time
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
from sqlmodel import Session

from claimlens.embeddings import Embedder, Embeddings, InputType
from claimlens.models import ModelCall


def short_hash(text: str) -> str:
    """Mã 8 ký tự đổi theo nội dung prompt, để biết hai lần gọi có dùng cùng prompt không."""
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def error_label(error: Exception) -> str:
    """Loại lỗi, thêm mã HTTP nếu có: 429 và 500 cần cách xử lý khác nhau."""
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTPStatusError {error.response.status_code}"
    return type(error).__name__  # lỗi của SDK Claude đã có tên riêng, như RateLimitError


@contextmanager
def track(
    session: Session, claim_id: int, purpose: str, model: str, prompt: str | None = None
) -> Iterator[ModelCall]:
    """Bao quanh ĐÚNG MỘT lần gọi model. Bên trong khối with, nơi gọi điền số token.

    Có lỗi thì vẫn ghi một dòng rồi để lỗi bay tiếp. Chỉ đặt lời gọi mạng trong khối with: hàm
    này commit session, nên việc ghi database dở dang bên trong cũng sẽ bị commit theo.
    """
    call = ModelCall(claim_id=claim_id, purpose=purpose, model=model, prompt=prompt)
    start = time.perf_counter()
    try:
        yield call  # nơi gọi chạy phần của nó ở đây
    except Exception as error:
        # Chỉ ghi LOẠI lỗi. Nơi gọi đã tự điền lý do cụ thể hơn thì giữ nguyên.
        call.error = call.error or error_label(error)
        raise
    finally:
        # Gồm cả thời gian đợi và gọi lại: đó là thời gian người dùng thật sự phải chờ.
        call.duration_ms = round((time.perf_counter() - start) * 1000)
        session.add(call)
        # Commit ngay: bước sau có lỗi và rollback thì số liệu của lần đã trả tiền vẫn còn.
        session.commit()


class TrackedEmbedder:
    """Bọc một Embedder khác và ghi số liệu mỗi lần gọi. Nơi dùng không cần biết có lớp bọc."""

    def __init__(self, inner: Embedder, session: Session, claim_id: int) -> None:
        self.inner = inner
        self.model = inner.model
        self.session = session
        self.claim_id = claim_id

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings:
        with track(self.session, self.claim_id, "search", self.model) as call:
            result = self.inner.embed(texts, input_type)
            call.input_tokens = result.tokens
            call.output_tokens = 0  # embedding trả về vector, không sinh ra chữ
            return result
