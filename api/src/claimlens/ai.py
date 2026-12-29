# KHÁI NIỆM: gọi LLM qua API và token
# - Là gì: gửi một HTTP request gồm lời dặn và tài liệu, model trả về câu trả lời. Thư viện
#   `anthropic` (SDK) bọc request đó, giống dùng SDK của Stripe thay vì tự gọi fetch.
#   Token là đơn vị model đọc và viết (khoảng vài ký tự), tiền tính theo số token vào và ra.
# - Mạnh: đọc được tài liệu mà không cần viết luật cho từng mẫu. Yếu: tốn tiền, chậm (vài giây),
#   có thể sai, và hai lần gọi có thể cho hai kết quả khác nhau.
# - Khi nào dùng: dữ liệu đầu vào đa dạng, khó tả bằng code. Việc tính toán thì để code làm.
# - Vì sao ở đây: mỗi bệnh viện một mẫu giấy. Cách khác: OCR + regex (gãy khi đổi mẫu).

from functools import lru_cache

from anthropic import Anthropic

from claimlens.config import get_settings


@lru_cache
def get_ai() -> Anthropic:
    """Nơi DUY NHẤT tạo client. Test thay hàm này bằng bản giả nên không gọi mạng."""
    key = get_settings().anthropic_api_key
    # Chuỗi rỗng (Docker truyền vào khi .env không có key) cũng coi như không có.
    return Anthropic(api_key=(key.get_secret_value() or None) if key else None)
