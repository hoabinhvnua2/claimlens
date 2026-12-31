"""Giá của từng model và công thức tính tiền. Nơi DUY NHẤT làm việc này."""

# USD cho 1 triệu token (vào, ra), tra tháng 12/2026. Giá có thể đổi.
# Giá Haiku ở đây là cho prompt dưới 100.000 token.
PRICES = {
    "claude-opus-5-6": (4.0, 20.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-haiku-5-5": (0.1, 0.5),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """None nếu không biết giá của model (model dự phòng, Voyage). Không biết KHÁC với miễn phí."""
    if model not in PRICES:
        return None
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
