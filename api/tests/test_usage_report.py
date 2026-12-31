"""Báo cáo chi phí và độ trễ, thử trên vài lần gọi tạo tay. Không cần database."""

import pytest

from claimlens.models import ModelCall
from claimlens.pricing import cost_usd
from claimlens.usage_report import money, percentile, report


def call(**changes: object) -> ModelCall:
    """Một lần gọi Haiku hợp lệ, giá đúng 0,0006 USD; test chỉ đổi thứ nó muốn thử."""
    values: dict[str, object] = {
        "claim_id": 1,
        "purpose": "agent",
        "model": "claude-haiku-5-5",
        "prompt": "abc",
        "input_tokens": 1_000,
        "output_tokens": 1_000,
        "duration_ms": 2_000,
    }
    return ModelCall(**(values | changes))


def test_cost_uses_both_prices() -> None:
    # 1.000 x 0,1 + 1.000 x 0,5 = 600, chia một triệu. approx: số thực có sai số nhỏ.
    assert cost_usd("claude-haiku-5-5", 1_000, 1_000) == pytest.approx(0.0006)
    assert cost_usd("voyage-4-lite", 1_000, 0) is None  # chưa biết giá, không phải miễn phí


def test_cached_tokens_have_their_own_prices() -> None:
    # Haiku: ghi 0,125 và đọc 0,01 USD mỗi triệu token.
    assert cost_usd("claude-haiku-5-5", 0, 0, cache_write_tokens=1_000_000) == 0.125
    assert cost_usd("claude-haiku-5-5", 0, 0, cache_read_tokens=1_000_000) == 0.01


def test_report_counts_cached_input() -> None:
    text = report([call(input_tokens=100, cache_write_tokens=100, cache_read_tokens=800)])

    assert "| 1 | 0 | 1000 | 80% | 1000 |" in text  # tổng token vào vẫn là 1.000


# Chạy test 5 lần, mỗi dòng một ca: (danh sách, phân vị, kết quả). Xem parametrize ở conftest.py.
@pytest.mark.parametrize(
    ("values", "percent", "expected"),
    [
        ([30, 10, 20], 50, 20),  # không cần xếp sẵn
        ([10, 20, 30, 40], 50, 20),
        (list(range(1, 21)), 95, 19),
        ([10, 20], 95, 20),  # ít mẫu: p95 chính là lần chậm nhất
        ([7], 50, 7),
    ],
)
def test_percentile_is_a_real_value(values: list[int], percent: int, expected: int) -> None:
    assert percentile(values, percent) == expected


def test_one_slow_call_moves_p95_but_not_p50() -> None:
    durations = [1_000] * 9 + [60_000]  # list nhân 9: chín phần tử giống nhau

    assert percentile(durations, 50) == 1_000
    assert percentile(durations, 95) == 60_000


def test_unknown_cost_is_shown_not_counted_as_free() -> None:
    lost = call(input_tokens=None, output_tokens=None, error="APITimeoutError")

    assert money([call()]) == "0.0006"
    assert money([call(), lost]) == "0.0006 (+1 lần không rõ)"
    assert money([lost]) == "không rõ"


def test_report_splits_work_prompts_and_waiting_time() -> None:
    search = call(
        purpose="search", model="voyage-4-lite", prompt=None, output_tokens=0, duration_ms=9_000
    )

    text = report([call(), call(prompt="new", error="stop_reason=max_tokens"), search])

    # Mỗi prompt một dòng, để so trước và sau khi sửa.
    assert (
        "| agent | claude-haiku-5-5 | abc | 1 | 0 | 1000 | 0% | 1000 | 0.0006 | 2.0 | 2.0 |" in text
    )
    assert "| agent | claude-haiku-5-5 | new | 1 | 1 |" in text
    # Hồ sơ 1: chờ Claude 2 lần x 2 giây, chờ Voyage 9 giây.
    assert "| 1 | 3 | 1 | 0.0012 (+1 lần không rõ) | 4.0 | 9.0 |" in text


def test_empty_report_says_so() -> None:
    assert "Chưa có" in report([])
