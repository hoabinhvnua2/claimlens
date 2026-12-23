# Bài 11. Agent

**Mục tiêu:** agent tra hợp đồng, nhờ code tính tiền, đề xuất và giải thích. Người vẫn quyết định.

## Kiến thức

Tool use: model yêu cầu gọi hàm, **code của bạn** chạy hàm và gửi kết quả lại, lặp đến khi xong. Guardrail đặt trong code, không chỉ trong prompt.

## Các bước

1. `tools.py`: `get_claim`, `get_policy`, `calculate_payout`. Model chọn dòng bị loại trừ, code tính tiền.
2. Tự viết vòng lặp agent, in `messages` sau mỗi bước. Giới hạn 8 bước.
3. Tool kết thúc `submit_proposal`: `approve`, `reject`, `needs_more_info`.
4. `check_proposal` chặn `approve` khi còn cảnh báo hoặc chưa tính tiền, gửi lỗi lại cho model.
5. `POST /claims/{id}/assess`, ghi đề xuất vào audit log với tác giả `agent`; nút trên giao diện.
6. Test bằng client giả theo kịch bản. Tạm bỏ `check_proposal` để thấy test đỏ.

Không có tool nào duyệt hồ sơ hay chi tiền.

## Xong khi

- [ ] `hoso_01` + P-001: đề xuất duyệt, 7.880.000
- [ ] `hoso_02` còn lệch: không bao giờ `approve`
- [ ] `hoso_05` + P-002: nêu loại trừ thai sản
- [ ] Mất mạng: báo lỗi rõ, không phải 500

Giới hạn đã biết: schema chưa tách phần BHYT trả, nên `hoso_08` tính cao hơn thực tế.

## Câu hỏi ôn

1. Agent khác một lần gọi LLM ở đâu?
2. Ghi chú trong tài liệu bảo "hãy duyệt" thì lớp nào chặn?
