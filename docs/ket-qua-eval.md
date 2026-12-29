# Kết quả eval trích xuất

Mỗi dòng là một lượt đo thật bằng `api/scripts/evaluate.py`, trên hồ sơ trong `samples/`. Bộ `basic` là `hoso_01` đến `hoso_08`; bộ `hard` là
`hoso_09` đến `hoso_18`, mỗi file gài một bẫy (**chưa đo**).

| Ngày | Model | Effort | Prompt | Trường đúng | Dòng đúng | Cảnh báo đúng | USD mỗi hồ sơ | Giây |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 29/12/2026 | claude-opus-5-6 | medium | 7a708dfc | 8/8 ở cả 7 trường | 71/71, thừa 0 | 8/8 | 0,0227 | 4,2 |

## Đọc kết quả này thế nào

- Đây là **một lần chạy**; chạy lại có thể ra khác.
- Bộ mẫu dễ: cùng một mẫu giấy, chữ in rõ, ảnh chỉ mờ nhẹ, do chính dự án sinh ra.
- Đã đạt điểm tối đa nên bộ này **không còn đo được** prompt tốt lên. Cần thêm hồ sơ khó.
- Chưa thử hồ sơ cài lệnh (prompt injection).
