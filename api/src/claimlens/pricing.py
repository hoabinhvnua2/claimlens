"""Giá của từng model và công thức tính tiền. Nơi DUY NHẤT làm việc này."""

from dataclasses import dataclass


@dataclass(frozen=True)  # frozen: tạo xong không sửa được, giống Readonly<T>
class Price:
    """USD cho 1 triệu token."""

    input: float
    output: float
    cache_write: float  # ghi cache 5 phút: 1,25 lần giá vào
    cache_read: float  # đọc cache: 5% hoặc 10% giá vào, tùy model


# Tra ngày 31/12/2026. Giá có thể đổi. Giá Haiku ở đây là cho prompt dưới 100.000 token.
PRICES = {
    "claude-opus-5-6": Price(4.0, 20.0, cache_write=5.0, cache_read=0.2),
    "claude-sonnet-5-6": Price(2.0, 10.0, cache_write=2.5, cache_read=0.1),
    "claude-haiku-5-5": Price(0.1, 0.5, cache_write=0.125, cache_read=0.01),
}


def cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
) -> float | None:
    """None nếu không biết giá của model (model dự phòng, Voyage). Không biết KHÁC với miễn phí.

    input_tokens là phần KHÔNG dính tới cache, đúng như API trả về. Bật cache mà quên hai tham số
    cuối thì tiền tính ra sẽ rẻ giả.
    """
    if model not in PRICES:
        return None
    price = PRICES[model]
    total = (
        input_tokens * price.input
        + output_tokens * price.output
        + cache_write_tokens * price.cache_write
        + cache_read_tokens * price.cache_read
    )
    return total / 1_000_000
