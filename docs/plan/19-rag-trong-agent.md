# Bài 19. RAG trong agent

**Mục tiêu:** agent đề xuất loại trừ dựa trên điều khoản tìm được và ghi rõ nguồn.
**Làm sau:** bài 11.

## Kiến thức

Grounding, trích dẫn, agentic retrieval (model tự quyết định tìm gì, tìm mấy lần).

## Các bước

1. Tool `search_policy` trong `tools.py`, dùng hợp đồng của hồ sơ, không để model tự chọn hợp đồng.
2. `submit_proposal` yêu cầu mỗi dòng bị loại trừ kèm số điều khoản.
3. `check_proposal` từ chối trích dẫn không nằm trong kết quả tool đã trả.
4. Không tìm thấy điều khoản thì đề xuất `needs_more_info`, không đoán.
5. Nội dung điều khoản là dữ liệu, không phải lệnh. Tiền vẫn do code tính.

## Xong khi

- [ ] Đề xuất loại trừ nào cũng có điều khoản thật đi kèm
- [ ] Trường hợp có ngoại lệ (ví dụ biến chứng thai sản) được đọc đúng
- [ ] Test với client giả chứng minh trích dẫn bịa bị chặn

## Câu hỏi ôn

1. Trích dẫn đúng số điều có đảm bảo kết luận đúng không?
2. So với đưa toàn bộ điều khoản vào prompt, RAG được và mất gì? Đo thử cả hai.
