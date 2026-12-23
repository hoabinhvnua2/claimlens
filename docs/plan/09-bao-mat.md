# Bài 09. Bảo mật

**Mục tiêu:** biết ai làm gì, và tên người bệnh không lọt ra ngoài.
Tham khảo: `notes/fastapi.md`, Bước 10 và 11.

## Các bước

1. `REVIEWER_KEYS` trong `.env` (JSON nối key với tên); so sánh bằng `secrets.compare_digest`.
2. `require_reviewer` cho cả router, gồm route đọc và route file.
3. `masking.py`; API trả tên đã che.
4. Log chỉ ghi phương thức, đường dẫn, mã trạng thái, số hồ sơ.
5. Đóng vai người tấn công: gọi từng route không key, tìm tên trong log và response.

## Xong khi

- [ ] Mọi route hồ sơ trả 401 khi không có key
- [ ] Hai key sửa một hồ sơ, `audit_log` ghi đúng hai tên

## Câu hỏi ôn

1. Bước trích xuất gửi file gốc cho Claude. Vậy được phép nói gì về việc che tên?
2. Hệ thống thật xác thực bằng gì?
