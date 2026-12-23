# Bài 01. Python cho dev TypeScript

**Mục tiêu:** đọc và viết được Python đủ cho dự án. Code tập để trong `scratch/` (thêm vào `.gitignore`).

## Kiến thức

| TypeScript | Python |
| --- | --- |
| `const x: number = 1` | `x: int = 1` |
| `string \| null` | `str \| None` |
| `{ a: 1 }` | `{"a": 1}` (dict, truy cập `d["a"]`) |
| `arr.map(f).filter(g)` | `[f(x) for x in arr if g(x)]` |
| template string | `f"Tổng {total:,}"` |
| `interface` | `class` với Pydantic hoặc `dataclass` |
| `try/catch` | `try/except` |
| `import { a } from "./b"` | `from claimlens.b import a` |

Khác biệt hay gây lỗi:

- Thụt lề là cú pháp, không có `{}`.
- Type hint **không được kiểm tra khi chạy**. `mypy` kiểm tra lúc viết, Pydantic kiểm tra lúc chạy.
- Giá trị mặc định kiểu list (`def f(a=[])`) bị dùng chung giữa các lần gọi.
- Decorator `@something` là hàm bọc một hàm khác.

## Bài tập

1. Viết `calculate_payout(total, excluded, deductible, percent, remaining) -> int`: tổng trừ khoản loại trừ và khấu trừ, nhân tỷ lệ, không âm, không vượt hạn mức còn lại. Chỉ dùng số nguyên.
2. Viết `mask_name("Nguyen Van An")` trả `"N***** V** A*"`.
3. Đọc một file JSON chứa danh sách dòng chi phí và tính tổng bằng comprehension.
4. Viết decorator `@timed` in thời gian chạy của hàm.
5. Chạy `uvx mypy scratch/` và sửa hết lỗi.

## Xong khi

- [ ] `calculate_payout(10_350_000, 0, 500_000, 80, 50_000_000)` trả `7_880_000`
- [ ] `mypy` sạch

## Câu hỏi ôn

1. Vì sao không dùng `float` cho tiền?
2. `async def` của Python khác gì `async function` của JS?
