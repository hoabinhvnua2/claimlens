# Bài 04. API hồ sơ

**Mục tiêu:** tải file lên, xem, sửa, duyệt; mọi thay đổi đều có dấu vết.
Tham khảo: `notes/fastapi.md`, Bước 6 đến 9.

## Các bước (mỗi bước một test)

1. `GET /claims`, `GET /claims/{id}` (404 khi không có).
2. `POST /claims`: chỉ PDF/JPEG/PNG, tối đa 10 MB, kiểm tra chữ ký đầu file, tự đặt tên file lưu trong `data/uploads/`. Nhận `policy_id`; hợp đồng không tồn tại trả 400.
3. `GET /claims/{id}/file`.
4. `PATCH /claims/{id}`: chỉ đổi trường được gửi, ghi giá trị cũ và mới vào `audit_log`.
5. `POST /claims/{id}/decision`: chỉ khi `needs_review`, duyệt lần hai trả 409.

## Xong khi

- [ ] Test phủ 201, 400, 404, 409, 413
- [ ] `file_path` và tên người bệnh không xuất hiện trong response

## Câu hỏi ôn

1. Vì sao không tin `content_type` và tên file client gửi?
2. `exclude_unset=True` phân biệt hai trường hợp nào?
