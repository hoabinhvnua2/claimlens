# Bài 14. Memory cho agent

**Mục tiêu:** agent nhớ ghi chú cũ của cùng bệnh viện.

## Các bước

1. Lấy 5 ghi chú gần nhất, cộng bản tóm tắt ghi chú cũ, viết lại sau mỗi 10 ghi chú.
2. Tool `recall_notes`, trả kèm số hồ sơ nguồn.
3. Che tên trong ghi chú, không phân biệt hoa thường.
4. Cập nhật tóm tắt chạy nền; thêm migration.

## Xong khi

- [ ] Agent trích đúng hồ sơ nguồn
- [ ] Ghi chú chứa câu ra lệnh không làm đổi số tiền hay vượt guardrail

## Câu hỏi ôn

1. Vì sao không nhét mọi ghi chú vào prompt? Khi nào cần vector search?
