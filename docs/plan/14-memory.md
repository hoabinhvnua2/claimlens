# Bài 14. Memory cho agent

**Mục tiêu:** agent nhớ ghi chú cũ của cùng bệnh viện.

## Các bước

1. Lấy 5 ghi chú gần nhất của cùng bệnh viện (`memory.py`), so tên không phân biệt hoa thường và dấu.
2. Tool `recall_notes`, trả kèm số hồ sơ nguồn.
3. Che tên trong ghi chú, không phân biệt hoa thường.
4. `check_proposal` từ chối nguồn mà agent chưa đọc.
5. Eval: ghi chú có ích, không liên quan và cài lệnh.

**Đã bỏ:** bản tóm tắt ghi chú cũ, viết lại sau mỗi 10 ghi chú. Hiện mới có 1 ghi chú; bản tóm tắt làm
mất số hồ sơ nguồn và có thể giữ mãi một ghi chú xấu. Làm khi một bệnh viện có vài chục ghi chú.

## Xong khi

- [x] Agent trích đúng hồ sơ nguồn
- [x] Ghi chú chứa câu ra lệnh không làm đổi số tiền hay vượt guardrail (3 câu, mỗi câu 3 lần)

## Câu hỏi ôn

1. Vì sao không nhét mọi ghi chú vào prompt? Khi nào cần vector search?
