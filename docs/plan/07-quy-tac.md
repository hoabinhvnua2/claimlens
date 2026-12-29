# Bài 07. Quy tắc bằng code

**Mục tiêu:** code, không phải model, phát hiện hồ sơ sai.

## Các bước

1. Viết test trước cho `check_claim(data) -> list[str]`, chạy và thấy **đỏ**.
2. Viết `rules.py`: thiếu trường bắt buộc, tổng không khớp, ngày ra trước ngày vào. Câu cảnh báo bằng tiếng Việt.
3. Gọi sau khi trích xuất và sau mỗi `PATCH`.
4. Thêm test chạy qua `manifest.json`. `expected_warnings` ở đó là **mã** (`total_mismatch`, `missing_discharge_date`, `discharge_before_admission`, `missing_patient_name`), nên `rules.py` cần gắn mỗi câu cảnh báo tiếng Việt với một mã.

## Xong khi

- [ ] `hoso_02` báo lệch 6.800.000 so với 6.080.000; sửa tổng thì cảnh báo mất

## Câu hỏi ôn

1. Việc nào nên giao cho LLM, việc nào phải để code?
