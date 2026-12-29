# Bài 21. Vận hành

**Mục tiêu:** biết hệ thống tốn bao nhiêu, chậm ở đâu, và không tụt chất lượng khi sửa.
**Làm sau:** bài 13.

## Kiến thức

Token, chi phí, độ trễ, prompt caching, timeout và retry, eval hồi quy.

## Các bước

1. Ghi cho mỗi lần gọi model: model, phiên bản prompt, token, thời gian, lỗi. Không ghi nội dung hồ sơ hay tên người bệnh.
2. Script tổng hợp chi phí và độ trễ mỗi hồ sơ.
3. Thử prompt caching, đo trước và sau.
4. Xử lý lỗi 429 và quá tải; xem SDK đã tự retry những gì.
5. Eval chạy trong CI theo lệnh tay, có ngưỡng do bạn đặt từ số đã đo. Test thường vẫn không gọi mạng.

## Xong khi

- [ ] Trả lời được: một hồ sơ tốn bao nhiêu tiền và bao lâu
- [ ] Một prompt cố ý làm hỏng bị eval phát hiện

## Câu hỏi ôn

1. Khi nào đổi sang model rẻ hơn là hợp lý?
2. Vì sao không chạy eval thật ở mọi commit?
