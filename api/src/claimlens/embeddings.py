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

from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, Protocol

import httpx

from claimlens.config import get_settings

DIMENSIONS = 1024  # số chiều của voyage-4. Đổi số này thì phải có migration và index lại.
InputType = Literal["document", "query"]


@dataclass
class Embeddings:
    vectors: list[list[float]]  # cùng thứ tự với các đoạn chữ gửi đi
    tokens: int  # để biết đã dùng bao nhiêu trong phần miễn phí


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings: ...


class VoyageEmbedder:
    """Gọi Voyage bằng HTTP thuần: một request POST, không cần cài SDK riêng."""

    def __init__(self, api_key: str, url: str, model: str, http: httpx.Client) -> None:
        self.api_key = api_key
        self.url = url
        self.model = model
        self.http = http  # truyền từ ngoài vào để test thay bằng bản không gọi mạng

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings:
        response = self.http.post(
            self.url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"input": texts, "model": self.model, "input_type": input_type},
        )
        response.raise_for_status()  # 401, 429... thành exception thay vì đọc nhầm dữ liệu
        body = response.json()
        # Mỗi phần tử có "index": sắp theo đó để không phụ thuộc thứ tự API trả về.
        data = sorted(body["data"], key=lambda item: item["index"])
        return Embeddings([item["embedding"] for item in data], body["usage"]["total_tokens"])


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
