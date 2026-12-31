# KHÁI NIỆM: embedding
# - Là gì: model đổi một đoạn chữ thành một dãy số (vector, ở đây 1024 số). Hai đoạn gần NGHĨA
#   thì hai vector gần nhau, dù không trùng từ nào ("sinh con" và "phẫu thuật lấy thai").
# - Mạnh: tìm theo nghĩa; rẻ và nhanh hơn hỏi LLM rất nhiều. Yếu: không giải thích được vì sao
#   giống; hay lẫn câu phủ định ("được trả" và "không được trả" nằm rất gần nhau); kém với mã số,
#   tên riêng.
# - Khi nào dùng: tìm trong tài liệu dài, gom nhóm, tìm trùng lặp.
# - Vì sao ở đây: điều khoản hợp đồng không dùng đúng từ người duyệt hỏi. Cách khác: tìm từ khóa
#   (bài 18 so hai cách), hoặc nhét cả hợp đồng vào prompt (được khi hợp đồng ngắn).
#
# KHÁI NIỆM: input_type ("document" hay "query")
# - Model thêm một câu dẫn khác nhau cho đoạn được lưu và cho câu hỏi, nên tìm chính xác hơn.
#
# KHÁI NIỆM: Protocol
# - Là gì: mô tả "object cần có method nào", giống interface của TypeScript. Class không cần khai
#   báo implements, chỉ cần đúng hình dạng.
# - Vì sao ở đây: code tìm kiếm nhận được cả client thật lẫn bản giả trong test.
#
# KHÁI NIỆM: retry có backoff
# - Là gì: gặp lỗi TẠM THỜI thì đợi rồi gọi lại, lần sau đợi lâu hơn lần trước. Giống retry và
#   retryDelay của TanStack Query.
# - Mạnh: tự vượt qua lỗi thoáng qua. Yếu: người dùng chờ lâu hơn; gọi lại quá dày thì dịch vụ đang
#   quá tải càng nặng.
# - Khi nào dùng: 429 (gọi quá nhanh), 5xx, mất mạng, và gọi lại không gây hại. KHÔNG dùng cho 400
#   hay 401: gọi lại vẫn sai.
# - Vì sao ở đây: agent hỏng ở bước tìm kiếm là mất luôn tiền các lượt Claude trước đó. Client của
#   Claude thì SDK đã tự làm việc này (ai.py). Cách khác: thư viện tenacity, thừa cho một vòng lặp.

import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal, Protocol

import httpx

from claimlens.config import get_settings

DIMENSIONS = 1024  # số chiều của voyage-4. Đổi số này thì phải có migration và index lại.
InputType = Literal["document", "query"]

# Số giây đợi trước lần gọi lại thứ 1 và thứ 2; hết danh sách thì báo lỗi.
# 429: hạn mức tính theo phút nên đợi 1, 2 giây là vô ích. Tổng 45 giây, giữ dưới một phút vì có
# người đang chờ.
RATE_LIMIT_WAITS = (15.0, 30.0)
OTHER_WAITS = (1.0, 2.0)  # 5xx hoặc mất mạng: thường hết rất nhanh


@dataclass
class Embeddings:
    vectors: list[list[float]]  # cùng thứ tự với các đoạn chữ gửi đi
    tokens: int  # để biết đã dùng bao nhiêu trong phần miễn phí


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings: ...


class VoyageEmbedder:
    """Gọi Voyage bằng HTTP thuần: một request POST, không cần cài SDK riêng."""

    def __init__(
        self,
        api_key: str,
        url: str,
        model: str,
        http: httpx.Client,
        wait: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = api_key
        self.url = url
        self.model = model
        self.http = http  # truyền từ ngoài vào để test thay bằng bản không gọi mạng
        self.wait = wait  # như trên: test không phải đợi thật

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings:
        body = self.post({"input": texts, "model": self.model, "input_type": input_type}).json()
        # Mỗi phần tử có "index": sắp theo đó để không phụ thuộc thứ tự API trả về.
        data = sorted(body["data"], key=lambda item: item["index"])
        return Embeddings([item["embedding"] for item in data], body["usage"]["total_tokens"])

    def post(self, payload: dict[str, Any]) -> httpx.Response:
        """Gửi request, gọi lại tối đa 2 lần nếu lỗi có vẻ tạm thời."""
        attempt = 0
        while True:
            try:
                response = self.http.post(
                    self.url, headers={"Authorization": f"Bearer {self.api_key}"}, json=payload
                )
                response.raise_for_status()  # 401, 429... thành exception
                return response
            except httpx.HTTPError as error:
                waits = waits_for(error)
                if attempt >= len(waits):
                    raise  # hết lượt, hoặc lỗi gọi lại cũng vô ích: để lỗi bay ra
                self.wait(waits[attempt])
                attempt += 1


def waits_for(error: httpx.HTTPError) -> tuple[float, ...]:
    """Các khoảng đợi cho loại lỗi này. Rỗng nghĩa là không gọi lại."""
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        if status == 429:
            return RATE_LIMIT_WAITS
        return OTHER_WAITS if status >= 500 else ()
    return OTHER_WAITS  # mất mạng, quá thời gian chờ


@lru_cache
def get_embedder() -> VoyageEmbedder:
    """Nơi DUY NHẤT tạo client Voyage."""
    settings = get_settings()
    if settings.voyage_api_key is None:
        raise RuntimeError("Chưa có VOYAGE_API_KEY trong .env")
    return VoyageEmbedder(
        settings.voyage_api_key.get_secret_value(),
        settings.voyage_url,
        settings.voyage_model,
        httpx.Client(timeout=30),
    )
