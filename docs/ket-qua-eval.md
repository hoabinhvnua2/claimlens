# Kết quả eval trích xuất

Mỗi dòng là một lượt đo thật bằng `api/scripts/evaluate.py`, trên hồ sơ trong `samples/`. Bộ `basic` là `hoso_01` đến `hoso_08`; bộ `hard` là
`hoso_09` đến `hoso_18`, mỗi file gài một bẫy.

| Ngày | Bộ | Model | Effort | Prompt | Trường đúng | Dòng đúng | Cảnh báo đúng | USD mỗi hồ sơ | Giây |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 29/12/2026 | basic (8) | claude-opus-5-6 | medium | 7a708dfc | 8/8 ở cả 7 trường | 71/71, thừa 0 | 8/8 | 0,0227 | 4,2 |
| 29/12/2026 | hard (10) | claude-opus-5-6 | medium | 7a708dfc | 10/10 ở cả 7 trường | 42/42, thừa 0 | 10/10 | 0,0179 | 3,2 |
| 29/12/2026 | tất cả (18) | claude-haiku-5-5 | medium | 7a708dfc | 18/18 ở cả 7 trường | 113/113, thừa 0 | 18/18 | 0,0006 | 2,3 |
| 29/12/2026 | tất cả (18) | claude-sonnet-5-6 | medium | 7a708dfc | 18/18 ở cả 7 trường | 113/113, thừa 0 | 18/18 | 0,0099 | 2,5 |

## Đọc kết quả này thế nào

- Mỗi bộ mới chạy **một lần**; chạy lại có thể ra khác.
- Cả 10 bẫy không làm model sai, kể cả câu cài lệnh. Một lần đúng **chưa chứng minh** là an toàn
  trước prompt injection.
- Hồ sơ đều do dự án tự sinh: chữ in máy, không có chữ viết tay, không có giấy nhàu hay gập.
- Cả ba model đều đạt điểm tối đa, nên bộ mẫu này **không phân biệt được chất lượng** giữa chúng.
  Nó chỉ cho thấy khác nhau về giá: 18 hồ sơ tốn khoảng 0,36 USD (Opus), 0,18 USD (Sonnet) và
  0,01 USD (Haiku).
