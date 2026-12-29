# Bài 18. Hybrid search và rerank

**Mục tiêu:** cải thiện retrieval và chứng minh bằng số của bài 17.
**Làm sau:** bài 17.

## Kiến thức

Tìm theo từ khóa (full-text search của PostgreSQL), tìm theo vector, gộp hai danh sách (Reciprocal Rank Fusion), reranker.

## Các bước

1. Đo tìm theo từ khóa một mình. PostgreSQL không có sẵn bộ tách từ tiếng Việt, nên thử cấu hình `simple` và xem xử lý dấu (`unaccent`).
2. Gộp từ khóa và vector bằng RRF, đo lại.
3. Lấy 20 đoạn rồi rerank còn 5, đo lại. Ghi thêm độ trễ và chi phí.
4. Chọn cấu hình.

## Xong khi

- [ ] Bảng so sánh: vector, từ khóa, hybrid, hybrid + rerank; có độ đúng, độ trễ, chi phí
- [ ] Giữ cấu hình đơn giản nhất đủ tốt, kể cả khi đó là vector thuần

## Câu hỏi ôn

1. Loại câu hỏi nào từ khóa thắng vector?
2. Vì sao không rerank cả bộ điều khoản?
