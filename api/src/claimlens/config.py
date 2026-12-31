# KHÁI NIỆM: pydantic-settings
# - Là gì: class đọc biến môi trường và file .env, có kiểm tra kiểu. Giống @nestjs/config kèm Joi.
# - Mạnh: cấu hình sai thì báo lỗi ngay; editor gợi ý được tên. Yếu: thêm một thư viện.
# - Khi nào dùng: ứng dụng có cấu hình khác nhau giữa các môi trường.
# - Vì sao ở đây: database ở máy bạn và trong Docker khác địa chỉ. Cách khác: os.environ (toàn str).
#
# KHÁI NIỆM: @lru_cache
# - Là gì: decorator nhớ kết quả của hàm, lần gọi sau trả lại kết quả cũ (memoize).
# - Mạnh: chỉ đọc .env một lần. Yếu: đổi cấu hình khi đang chạy thì không thấy.
# - Khi nào dùng: hàm tốn công và luôn ra cùng kết quả.
# - Vì sao ở đây: cả app dùng chung một Settings. Cách khác: biến toàn cục (khó thay khi test).

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# File này nằm ở api/src/claimlens/, đi lên 3 cấp là thư mục gốc của repo.
# Trong container không có file .env: Docker Compose truyền thẳng biến môi trường.
ENV_FILE = Path(__file__).parents[3] / ".env"


class Settings(BaseSettings):
    # extra="ignore": .env có biến khác (ví dụ POSTGRES_PASSWORD) thì bỏ qua, không báo lỗi.
    # env_ignore_empty: biến để trống (Docker truyền "" khi .env không có) coi như không khai.
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql+psycopg://postgres:dev@127.0.0.1:5432/claimlens"
    upload_dir: str = "data/uploads"

    # API key của người duyệt -> tên người đó. Trong .env viết dạng JSON:
    #   REVIEWER_KEYS='{"mot-chuoi-ngau-nhien-dai":"an"}'
    # Để trống thì KHÔNG AI vào được (đóng cửa khi quên cấu hình, an toàn hơn mở cửa).
    # repr=False: in object Settings ra thì không lộ key.
    reviewer_keys: dict[str, str] = Field(default_factory=dict, repr=False)

    # SecretStr: in ra hay ghi log chỉ thấy "**********", muốn lấy giá trị phải gọi
    # get_secret_value(). Để trống thì SDK tự tìm cách đăng nhập khác trên máy.
    anthropic_api_key: SecretStr | None = None
    # Haiku rẻ nhất và đúng 18/18 trên samples/ (docs/ket-qua-eval.md). Đổi model thì đo lại.
    claude_model: str = "claude-haiku-5-5"
    # Model của agent, tách riêng để đổi mà không ảnh hưởng trích xuất. Chưa được đo (bài 20).
    agent_model: str = "claude-haiku-5-5"
    # Cache phần đầu hội thoại của agent (khái niệm ở agent.py). Tắt được để đo so sánh.
    agent_prompt_cache: bool = True
    # Mức "cố gắng" suy nghĩ của model: càng cao càng tốn token và chậm hơn.
    claude_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"

    # Voyage AI (embedding). Key tạo trong MongoDB Atlas; key cũ từ voyageai.com thì đổi
    # VOYAGE_URL thành https://api.voyageai.com/v1/embeddings.
    voyage_api_key: SecretStr | None = None
    voyage_url: str = "https://ai.mongodb.com/v1/embeddings"
    voyage_model: str = "voyage-4-lite"  # rẻ nhất trong dòng voyage-4
    voyage_rerank_url: str = "https://ai.mongodb.com/v1/rerank"
    voyage_rerank_model: str = "rerank-3-lite"  # bản nhẹ, có hạn mức miễn phí


@lru_cache
def get_settings() -> Settings:
    return Settings()
