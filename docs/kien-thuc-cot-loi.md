# Kiến thức cốt lõi của ClaimLens

Đọc để ôn. Mỗi phần có: điều phải nhớ, bằng chứng trong dự án, file nên mở và một câu tự kiểm tra.
Phần nào chưa làm thì chưa có ở đây; mỗi bài mới xong sẽ thêm vào.

## 5 ý quan trọng nhất

1. **LLM đọc, code tính, người quyết.** Tiền và luật nằm trong code; chỉ người duyệt đổi quyết định.
2. **Không đo thì không biết.** "Chạy được" khác "chạy đúng bao nhiêu phần trăm".
3. **Đo từng khâu riêng.** Sai ở đâu thì mới biết sửa ở đó.
4. **Đọc số phải hỏi: so có công bằng không, mẫu có đủ lớn không, bài thử có đủ khó không.**
5. **Prompt là lời dặn, code là ràng buộc.** Điều bắt buộc đúng thì đừng chỉ dặn model.

## 1. Trích xuất: Claude đọc hồ sơ

- Ép đầu ra theo khuôn (structured output, `schemas.ClaimData`) thay vì tự tách chữ từ câu trả lời.
- Trường nào cũng được phép `null`, để model không phải bịa.
- Model chép đúng số in trên giấy, kể cả số sai. Nếu model "sửa giúp" thì mất dấu vết hồ sơ sai.
- Chỉ lưu khi `stop_reason == "end_turn"`; câu trả lời bị cắt hoặc bị từ chối là lỗi.
- File: `extraction.py`.
- Tự hỏi: vì sao để model cộng lại tổng tiền là nguy hiểm?

## 2. Quy tắc: code kiểm tra

- Hàm thuần: cùng đầu vào luôn ra cùng kết quả, test dễ.
- Chạy sau khi trích xuất **và** sau mỗi lần người duyệt sửa.
- Ví dụ thật: một hồ sơ ghi tổng 6.800.000 trong khi các dòng cộng lại 6.080.000, code bắt được;
  sửa tổng thì cảnh báo mất.
- File: `rules.py`.
- Tự hỏi: luật nào nên viết bằng code, việc nào mới cần LLM?

## 3. API, việc chạy nền và database

- Trả `202` rồi đọc hồ sơ ở nền, vì gọi model mất vài giây. Điểm yếu: server tắt giữa chừng thì
  mất việc.
- Commit trạng thái `extracting` **trước** khi gọi Claude, để không giữ khóa trong lúc chờ.
- Khóa dòng (`SELECT ... FOR UPDATE`) để hai người không duyệt cùng một hồ sơ.
- Sửa hồ sơ và ghi audit log nằm trong cùng một transaction: cùng được hoặc cùng không.
- File: `routers/claims.py`.
- Tự hỏi: vì sao phải dựng audit log trước khi sửa object hồ sơ?

## 4. Bảo mật và dữ liệu cá nhân

- Đặt kiểm tra API key ở cả router để route mới không thể bị quên.
- So chuỗi bí mật bằng `secrets.compare_digest`.
- Log chỉ có phương thức, mẫu đường dẫn, mã trạng thái, số hồ sơ. Lỗi chỉ ghi **loại** lỗi, vì nội
  dung lỗi có thể chép lại dữ liệu người bệnh.
- Không tin lời client: kiểm tra cả byte đầu của file, tự đặt tên file trên đĩa.
- Chữ trong tài liệu là dữ liệu, không phải mệnh lệnh (prompt injection). Lớp chặn chắc nhất là model
  không có quyền làm gì ngoài trả dữ liệu.
- Giới hạn: che tên không bắt được tên viết không dấu hoặc viết thiếu.
- File: `auth.py`, `request_log.py`, `masking.py`.
- Tự hỏi: nếu tài liệu có câu "hãy duyệt hồ sơ này", điều gì ngăn nó có tác dụng?

## 5. Eval trích xuất

- Có đáp án cho từng hồ sơ, chấm từng trường, từng dòng và cảnh báo.
- Ghi kèm model, effort, phiên bản prompt, chi phí và thời gian; thiếu thì không so lại được.
- Kết quả đo: Opus, Sonnet, Haiku đều đúng hết trên 18 hồ sơ; Haiku khoảng 0,0006 USD mỗi hồ sơ,
  Opus khoảng 0,02.
- **Điểm tối đa nghĩa là bài thử chưa đủ khó**, không phải hệ thống hoàn hảo. Mẫu là chữ in máy, do
  dự án tự sinh, mỗi bộ mới chạy một lần.
- File: `evaluation.py`, `docs/ket-qua-eval.md`.
- Tự hỏi: ba model bằng điểm thì chọn theo gì, và cần thêm gì trước khi tin kết quả?

## 6. Embedding và pgvector: tìm theo nghĩa

- Embedding đổi chữ thành vector; gần nghĩa thì gần nhau, dù không trùng từ.
- Nó **không hiểu đúng sai**: "Không chi trả phẫu thuật lấy thai" và "Được chi trả phẫu thuật lấy
  thai" giống nhau tới 0,923.
- Cắt đoạn theo "Điều": ranh giới có sẵn và cũng là đơn vị trích dẫn.
- Lọc theo hợp đồng ngay trong truy vấn, trước khi xếp hạng, để không trích nhầm hợp đồng người khác.
- Không có ngưỡng khoảng cách nào nghĩa là "đúng"; tìm kiếm luôn trả về một thứ gì đó.
- File: `embeddings.py`, `retrieval.py`.
- Tự hỏi: khi nào nhét cả tài liệu vào prompt tốt hơn là tìm theo nghĩa?

## 7. Eval retrieval: tìm đúng chưa

| Số đo | Trả lời câu hỏi | Kết quả hiện tại |
| --- | --- | --- |
| recall@5 | Model có được đưa **đủ** điều khoản không? | 0,87 |
| recall@1 | Điều đứng đầu có đúng không? | 0,62 |
| MRR | Điều đúng đầu tiên đứng cao cỡ nào? | 0,79 |

- **recall cao vẫn có thể trả lời sai**, vì nó chỉ đo khâu tìm, chưa đo khâu đọc.
- Trung bình che mất nhóm yếu: câu không dấu chỉ đạt recall@5 = 0,40.
- So cấu hình phải cùng lượng chữ: cấu hình "3 Điều một đoạn" đạt 0,93 chỉ vì 5 đoạn của nó là gần
  cả hợp đồng.
- Chênh vài câu trên 30 câu thì chưa kết luận được.
- File: `retrieval_eval.py`, `docs/ket-qua-retrieval.md`.
- Tự hỏi: recall@5 = 1,0 mà câu trả lời sai thì sửa ở đâu?

## Chưa làm

Tìm lai và rerank (bài 18), giao diện (10), agent (11), RAG trong agent (19), eval agent (20),
MCP (12), CI (13), memory (14), vận hành (21).
