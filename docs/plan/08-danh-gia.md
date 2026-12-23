# Bài 08. Đánh giá độ chính xác

**Mục tiêu:** có số đo thay cho cảm giác. Đây là kỹ năng cốt lõi của AI engineer.

## Các bước

1. `scripts/evaluate.py`: so từng trường với đáp án, ghi tên model, ngày, số token.
2. Chữ: bỏ khác biệt hoa thường và dấu câu. Tiền và ngày: khớp tuyệt đối.
3. Chạy (tốn tiền, xác nhận trước), in bảng Markdown.
4. Với mỗi trường sai, mở PDF tìm chỗ model đọc nhầm, rồi mới sửa prompt. Đo lại và giữ cả hai kết quả.
5. Thử một model khác, so độ đúng và chi phí.

## Xong khi

- [ ] Có bảng đúng trên 8 cho từng trường và chi phí mỗi hồ sơ

## Câu hỏi ôn

1. Sửa prompt đến khi đúng 8/8 có nguy cơ gì?
2. Vì sao chạy hai lần có thể ra kết quả khác nhau?
