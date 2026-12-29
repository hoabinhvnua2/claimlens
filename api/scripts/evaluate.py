"""Chấm độ chính xác trích xuất trên samples/. MỖI HỒ SƠ LÀ MỘT LẦN GỌI TỐN TIỀN.

Chạy trong api/:
  uv run python scripts/evaluate.py                  # chỉ cho biết sẽ gọi gì, chưa gọi
  uv run python scripts/evaluate.py --yes            # gọi thật cả 18 hồ sơ
  uv run python scripts/evaluate.py --yes --group hard   # chỉ 10 hồ sơ khó
  uv run python scripts/evaluate.py --yes --model claude-sonnet-5-6 hoso_01.pdf hoso_02.pdf
"""

# KHÁI NIỆM: argparse
# - Là gì: module chuẩn đọc tham số dòng lệnh, giống thư viện commander của Node.
# - Mạnh: tự sinh --help, báo lỗi khi gõ sai. Yếu: khai báo hơi dài.
# - Vì sao ở đây: cần chọn model, file và xác nhận tốn tiền. Cách khác: tự đọc sys.argv.

import argparse
import sys
from datetime import datetime
from pathlib import Path

from claimlens.ai import get_ai
from claimlens.config import get_settings
from claimlens.evaluation import report, run_eval

ROOT = Path(__file__).parents[2]
SAMPLES = ROOT / "samples"
RESULTS = ROOT / "data" / "eval"  # data/ không được commit


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description="Chấm độ chính xác trích xuất")
    parser.add_argument("files", nargs="*", help="tên file trong samples/; bỏ trống là tất cả")
    parser.add_argument("--yes", action="store_true", help="đồng ý gọi Claude thật (tốn tiền)")
    parser.add_argument("--group", choices=["basic", "hard"], help="chỉ đo một bộ")
    parser.add_argument("--model", help="đổi model cho lượt đo này")
    parser.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"])
    args = parser.parse_args()

    settings = get_settings()
    changes = {"claude_model": args.model, "claude_effort": args.effort}
    # model_copy: bản sao có vài trường khác, không sửa settings dùng chung.
    settings = settings.model_copy(update={k: v for k, v in changes.items() if v})

    if not args.yes:
        count = len(args.files) or f"bộ {args.group or 'tất cả'}: các"
        print(f"Sẽ gọi {settings.claude_model} cho {count} hồ sơ. Thêm --yes để chạy thật.")
        return

    now = datetime.now()
    scores = run_eval(get_ai(), settings, SAMPLES, args.files, args.group)
    if not scores:
        print("Không có file nào khớp trong manifest.json")
        return
    text = report(scores, settings, f"{now:%Y-%m-%d %H:%M}", args.group)
    print(text)

    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = RESULTS / f"{now:%Y%m%d-%H%M%S}.md"
    saved.write_text(text, encoding="utf-8")
    print(f"Đã lưu: {saved}")


if __name__ == "__main__":
    main()
