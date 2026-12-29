# Bài 20. Đánh giá agent

**Mục tiêu:** biết agent đề xuất đúng đến đâu, không chỉ chạy được.
**Làm sau:** bài 19.

## Kiến thức

Chấm bằng code (kết luận, số tiền, điều khoản, tool đã gọi) và chấm bằng LLM (lời giải thích). Chạy nhiều lần vì kết quả dao động.

## Các bước

1. Bộ tình huống có đáp án: kết luận, số tiền, điều khoản phải trích.
2. `scripts/evaluate_agent.py`: chấm bằng code, ghi số bước, token, thời gian. Mỗi tình huống chạy nhiều lần.
3. LLM judge chấm lời giải thích theo tiêu chí viết sẵn.
4. Tự chấm tay 10 trường hợp rồi so với judge.
5. Xác nhận chi phí trước mỗi lần chạy thật.

## Xong khi

- [ ] Có bảng: tỉ lệ đúng từng tiêu chí, chi phí và thời gian mỗi hồ sơ
- [ ] Biết judge lệch với bạn ở đâu

## Câu hỏi ôn

1. Việc gì chấm bằng code được thì vì sao không nên giao cho judge?
2. Đúng 4/5 lần có chấp nhận được không, với bài toán bồi thường?
