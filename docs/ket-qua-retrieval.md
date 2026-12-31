# Kết quả đo retrieval

`api/scripts/evaluate_retrieval.py` trên `samples/retrieval.json`: 35 câu, 30 câu có đáp án.
Đo ngày 29/12/2026, một lần.

| Cấu hình | Model | recall@1 | recall@3 | recall@5 | MRR |
| --- | --- | --- | --- | --- | --- |
| A. mỗi Điều một đoạn (đang dùng) | voyage-4-lite | 0,62 | 0,83 | 0,87 | 0,79 |
| B. bỏ tiêu đề | voyage-4-lite | 0,70 | 0,85 | 0,88 | 0,85 |
| C. 3 Điều một đoạn (xem lưu ý) | voyage-4-lite | 0,70 | 0,90 | 0,93 | 0,84 |
| D. model lớn hơn | voyage-4 | 0,72 | 0,88 | 0,90 | 0,85 |

Theo kiểu câu hỏi, cấu hình A:

| Kiểu | Số câu | recall@1 | recall@5 | MRR |
| --- | --- | --- | --- | --- |
| thường | 14 | 0,71 | 1,00 | 0,89 |
| đời thường | 11 | 0,68 | 0,91 | 0,88 |
| không dấu | 5 | 0,20 | 0,40 | 0,30 |

## Đọc thế nào

- **Câu không dấu hỏng nặng.** Đây là khác biệt lớn và rõ nhất.
- **C không so trực tiếp được.** Một đoạn chứa 3 Điều, nên top 5 của C là 15 Điều: gần hết P-001 và
  toàn bộ P-002. So theo cùng lượng chữ (C top 1 với A top 3) thì C đạt 0,70 còn A đạt 0,83.
- **Chênh lệch giữa A, B, D còn nhỏ.** Mỗi câu chiếm khoảng 3 điểm phần trăm, mẫu quá ít để kết
  luận. Chưa đổi cấu hình.
- **Không đặt được ngưỡng "không có đáp án".** Khoảng cách đứng đầu của câu có đáp án (0,340 đến
  0,784) chồng lên câu không có đáp án (0,438 đến 0,679).
- Câu hỏi và đáp án do cùng một người viết điều khoản soạn ra; **cần người khác soát lại**.

## Bài 18: tìm lai và rerank

`api/scripts/evaluate_hybrid.py`, cùng bộ câu hỏi, ngày 29/12/2026, một lần.

| Cách tìm | recall@1 | recall@3 | recall@5 | MRR | recall@5 không dấu |
| --- | --- | --- | --- | --- | --- |
| vector | 0,62 | 0,83 | 0,87 | 0,79 | 0,40 |
| từ khóa | 0,63 | 0,77 | 0,80 | 0,78 | 1,00 |
| **hybrid (đang dùng)** | 0,60 | 0,88 | 0,97 | 0,79 | 1,00 |
| vector + rerank | 0,78 | 0,90 | 0,93 | 0,88 | 0,60 |
| hybrid + rerank | 0,85 | 0,97 | 1,00 | 0,95 | 1,00 |

- Rerank: `rerank-3-lite`, 10 đoạn mỗi câu, khoảng 500 token mỗi câu (nằm trong hạn mức miễn phí),
  trung bình 0,39 giây mỗi lần gọi, không tính thời gian đợi giới hạn tốc độ.
- Độ trễ của vector, từ khóa và hybrid **chưa đo riêng**.

**Chọn hybrid, chưa dùng rerank.** Model sẽ nhận 5 đoạn, nên recall@5 quan trọng nhất; rerank chỉ
thêm 0,03 (khoảng một câu trên 30) mà tốn thêm một request mỗi câu hỏi, trong gói đang bị giới hạn
tốc độ. Xem lại nếu chỉ đưa 1 đến 3 đoạn: lúc đó rerank hơn rõ (recall@1 0,85 so với 0,60).

**Chưa tin hẳn được:** cấu hình được chọn trên chính bộ câu hỏi dùng để đo, câu không dấu chỉ có 5,
và hợp đồng nhỏ (15 đến 21 điều) nên top 10 đã là phần lớn hợp đồng.
