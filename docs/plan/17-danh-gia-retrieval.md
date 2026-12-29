# Bài 17. Đo retrieval

**Mục tiêu:** biết tìm kiếm đúng đến đâu trước khi đưa cho model.
**Làm sau:** bài 16.

## Kiến thức

Recall@k, MRR, bộ câu hỏi chuẩn. Lỗi ở khâu tìm khác lỗi ở khâu trả lời.

## Các bước

1. `samples/retrieval.json`: ít nhất 30 câu hỏi, mỗi câu ghi điều khoản đúng. Tự viết và tự soát. Có cả câu viết kiểu đời thường, câu không dấu và câu **không có đáp án**.
2. `scripts/evaluate_retrieval.py`: tính recall@1, recall@5, MRR; in các câu trượt.
3. Đo mốc ban đầu.
4. Thử cỡ đoạn khác, model khác, mỗi lần đổi một thứ và ghi lại.

## Xong khi

- [ ] Có bảng số của ít nhất 3 cấu hình
- [ ] Nói được vì sao từng câu trượt trong cấu hình đã chọn

## Câu hỏi ôn

1. Recall@5 cao mà câu trả lời vẫn sai thì lỗi ở đâu?
2. Vì sao cần câu hỏi không có đáp án?
