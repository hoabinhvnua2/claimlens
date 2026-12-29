"""Đọc thử hồ sơ mẫu bằng Claude thật. MỖI FILE LÀ MỘT LẦN GỌI TỐN TIỀN.

Chạy trong api/:  uv run python scripts/extract_sample.py hoso_01.pdf
Không đụng database, chỉ in kết quả, số token, thời gian và chi phí ước tính.
"""

import sys
import time
from pathlib import Path

from claimlens.ai import get_ai
from claimlens.config import get_settings
from claimlens.extraction import extract
from claimlens.masking import mask_name

SAMPLES = Path(__file__).parents[2] / "samples"
MEDIA_TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".png": "image/png"}

# USD cho 1 triệu token (vào, ra) của claude-opus-5-6, tra tháng 12/2026. Giá có thể đổi.
PRICES = {"claude-opus-5-6": (4.0, 20.0)}


def main() -> None:
    # Console Windows mặc định không in được tiếng Việt.
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    settings = get_settings()

    # sys.argv: tham số dòng lệnh, giống process.argv. Không đưa gì thì đọc hoso_01.
    for name in sys.argv[1:] or ["hoso_01.pdf"]:
        path = SAMPLES / name
        start = time.perf_counter()
        try:
            result = extract(get_ai(), path.read_bytes(), MEDIA_TYPES[path.suffix], settings)
        except Exception as error:  # noqa: BLE001 - chỉ in loại lỗi, rồi đọc file tiếp
            print(f"{name}: lỗi {type(error).__name__}")
            continue
        seconds = time.perf_counter() - start

        data = result.data
        data.patient_name = mask_name(data.patient_name)  # không in tên đầy đủ ra màn hình
        print(f"===== {name} =====")
        print(data.model_dump_json(indent=2))
        print(f"model: {result.model}, effort: {settings.claude_effort}")
        print(f"token: {result.input_tokens} vào, {result.output_tokens} ra")
        print(f"thời gian: {seconds:.1f} giây")
        if result.model in PRICES:
            price_in, price_out = PRICES[result.model]
            cost = (result.input_tokens * price_in + result.output_tokens * price_out) / 1_000_000
            print(f"chi phí ước tính: {cost:.4f} USD")


if __name__ == "__main__":
    main()
