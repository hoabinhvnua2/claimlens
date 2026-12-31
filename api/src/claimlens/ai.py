# KHÁI NIỆM: gọi LLM qua API và token
# - Là gì: gửi một HTTP request gồm lời dặn và tài liệu, model trả về câu trả lời. Thư viện
#   `anthropic` (SDK) bọc request đó, giống dùng SDK của Stripe thay vì tự gọi fetch.
#   Token là đơn vị model đọc và viết (khoảng vài ký tự), tiền tính theo số token vào và ra.
# - Mạnh: đọc được tài liệu mà không cần viết luật cho từng mẫu. Yếu: tốn tiền, chậm (vài giây),
#   có thể sai, và hai lần gọi có thể cho hai kết quả khác nhau.
# - Khi nào dùng: dữ liệu đầu vào đa dạng, khó tả bằng code. Việc tính toán thì để code làm.
# - Vì sao ở đây: mỗi bệnh viện một mẫu giấy. Cách khác: OCR + regex (gãy khi đổi mẫu).
#
# KHÁI NIỆM: timeout
# - Là gì: chờ quá số giây này thì bỏ, coi như lỗi. Giống AbortSignal.timeout() của fetch.
# - Mạnh: một request treo không giữ người dùng và thread mãi. Yếu: đặt quá ngắn thì bỏ cả câu trả
#   lời sắp xong, mà token đã sinh ra vẫn có thể bị tính tiền.
# - Vì sao ở đây: mặc định của SDK là 10 phút MỖI lần thử. Lượt chậm nhất từng đo khoảng 8 giây, nên
#   120 giây vẫn rất rộng.

from functools import lru_cache

from anthropic import Anthropic, Timeout

from claimlens.config import get_settings

# connect: riêng việc nối tới server thì 5 giây là đủ biết có mạng hay không.
TIMEOUT = Timeout(120, connect=5)
# SDK tự gọi lại khi gặp 429, 5xx, mất mạng hay quá thời gian, có backoff và nghe theo header
# Retry-After. 2 cũng là mặc định; viết ra để thấy trường hợp xấu nhất: 3 lần x 120 giây.
MAX_RETRIES = 2


@lru_cache
def get_ai() -> Anthropic:
    """Nơi DUY NHẤT tạo client. Test thay hàm này bằng bản giả nên không gọi mạng."""
    key = get_settings().anthropic_api_key
    # Chuỗi rỗng (Docker truyền vào khi .env không có key) cũng coi như không có.
    return Anthropic(
        api_key=(key.get_secret_value() or None) if key else None,
        timeout=TIMEOUT,
        max_retries=MAX_RETRIES,
    )
