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

from pydantic_settings import BaseSettings, SettingsConfigDict

# File này nằm ở api/src/claimlens/, đi lên 3 cấp là thư mục gốc của repo.
# Trong container không có file .env: Docker Compose truyền thẳng biến môi trường.
ENV_FILE = Path(__file__).parents[3] / ".env"


class Settings(BaseSettings):
    # extra="ignore": .env có biến khác (ví dụ POSTGRES_PASSWORD) thì bỏ qua, không báo lỗi.
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:dev@127.0.0.1:5432/claimlens"
    upload_dir: str = "data/uploads"


@lru_cache
def get_settings() -> Settings:
    return Settings()
