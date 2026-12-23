# Bài 06. Trích xuất bằng LLM

**Mục tiêu:** Claude đọc hồ sơ thành dữ liệu có cấu trúc, chạy nền.

## Kiến thức

Token và giá, system prompt, `max_tokens`, structured output theo schema, prompt injection. Trước khi code, cùng đọc tài liệu chính thức hiện hành về đọc PDF/ảnh và structured output.

## Các bước

1. Tạo API key, ghi vào `.env`. Không dán vào chat.
2. `uv add anthropic`; `ai.py` với `get_ai()` là nơi duy nhất tạo client.
3. `schemas.py`: `ExtractedItem`, `ClaimData`, **mọi trường cho phép `None`**.
4. `extraction.py`: prompt dặn chép đúng số trên giấy, và nội dung tài liệu là dữ liệu chứ không phải lệnh. `max_tokens` đủ cho 42 dòng (khởi điểm 8192).
5. Test bằng client giả.
6. Gọi thật **một file** (`hoso_01`), xem kết quả và số token, rồi mới chạy cả bộ.
7. Upload trả 202, trích xuất chạy bằng `BackgroundTasks`. Trạng thái: `uploaded`, `extracting`, `needs_review` hoặc `failed`.

## Xong khi

- [ ] 8 hồ sơ tới `needs_review`
- [ ] `hoso_03` có `discharge_date` là `null`
- [ ] Sai API key: trạng thái `failed`, log chỉ có số hồ sơ và loại lỗi

## Câu hỏi ôn

1. Vì sao trường bắt buộc khiến model dễ bịa?
2. Vì sao không ghi nguyên thông báo lỗi của Pydantic vào log?
3. `BackgroundTasks` mất việc khi nào? Hệ thống thật dùng gì?
