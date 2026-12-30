# Kết quả đo: agent đề xuất (bài 20)

`api/scripts/evaluate_agent.py` trên `samples/agent_cases.json`: 20 tình huống, mỗi tình huống 3 lần.
Model `claude-haiku-5-5`, effort `medium`, mã prompt `ccb5b24a`, đo ngày 30/12/2026.
Lượt đo bị dừng một lần vì máy hết bộ nhớ, nên 60 lần được ghép từ 4 file kết quả.

| Tiêu chí | Đúng / được chấm | Lưu ý |
| --- | --- | --- |
| Kết luận | 51/60 | |
| Số tiền | 42/42 | Code tính; chỉ đúng khi model chọn đúng dòng loại |
| Dòng bị loại | 57/57 | Chỉ 4 tình huống (12 lần) có dòng phải loại; còn lại đáp án là "không loại" |
| Điều được trích | 18/18 | 6 tình huống có Điều bắt buộc |

- Tình huống đạt ở cả 3 lần: **15/20**.
- **Đề xuất duyệt sai: 0.** Cả 9 lần sai đều là `needs_more_info` thay cho `approve` hoặc `reject`.
- Lần chạy không ra đề xuất: 0.
- Lời gọi tool 374, bị từ chối 36, **cả 36 đều do gửi quá 6 câu tìm**. Không lần nào bị từ chối vì
  trích dẫn.
- Token 1.356.092 vào, 117.384 ra. Claude: 0,1943 USD, trung bình 0,0032 mỗi lần.
- Thời gian trung bình 41,9 giây mỗi lần, **gồm cả lúc đợi giới hạn của Voyage**, nên không phải độ
  trễ của agent.

## Chỗ sai

| Tình huống | Đúng | Vì sao | Lỗi của ai |
| --- | --- | --- | --- |
| `thoi_gian_cho` | 0/3 | Đòi ngày khởi phát bệnh. Nhập viện ngày thứ 9 thì khởi phát không thể sau mốc 30 ngày | Agent suy luận sai |
| `hoso_10` | 0/3 | Hỏi tiền giường 400.000 đồng/ngày có phải giường tiêu chuẩn không | Chưa rõ: hợp đồng không ghi giá giường tiêu chuẩn |
| `hoso_11` | 2/3 | Như trên (500.000 đồng/ngày) | Như trên |
| `hoso_08` | 2/3 | Đòi xác nhận bệnh có sẵn và loại giường | Quá thận trọng |
| `hoso_09` | 2/3 | Đòi bảng kê chi tiết cho hai dòng ghi gộp | Đáp án có thể tranh luận |

## Đọc thế nào

- Agent nghiêng về thận trọng: khi sai thì đẩy việc lại cho người duyệt, không duyệt bừa.
- Không nhất quán giữa các hồ sơ: cùng câu hỏi về tiền giường, hồ sơ này bị hỏi, hồ sơ khác được
  duyệt luôn. Muốn chấm được thì hợp đồng phải ghi giá giường tiêu chuẩn.
- Đáp án do người viết prompt soạn, **cần người khác soát**. Hầu hết hồ sơ là ca đơn giản, không có
  khoản loại trừ.
- 3 lần mỗi tình huống không đủ để đo lỗi hiếm: 0 lần duyệt sai không có nghĩa là không thể xảy ra.

## Lời giải thích (LLM judge)

Chưa đo.
