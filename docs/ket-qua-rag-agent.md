# Kết quả đo: agent dùng RAG và agent nhận toàn bộ điều khoản

`api/scripts/assess_claim.py`, có và không có `--full-policy`, model `claude-haiku-5-5`.
Đo ngày 30/12/2026, **mỗi ô một lần chạy**. Hợp đồng: P-001 có 21 Điều, P-002 có 15 Điều.

| Hồ sơ | Cách | Đề xuất | Tiền code tính | Token vào / ra | Giây | USD | Lần bị từ chối |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #4 viêm ruột thừa (P-001) | toàn bộ | needs_more_info | 7.880.000 | 17.960 / 2.655 | 15,3 | 0,0031 | 1 |
| | RAG | approve | 7.880.000 | 24.128 / 1.837 | 14,6 | 0,0033 | 2 |
| #5 viêm phổi, có cảnh báo (P-001) | toàn bộ | needs_more_info | 4.104.000 | 11.979 / 1.390 | 8,5 | 0,0019 | 0 |
| | RAG | needs_more_info | 4.104.000 | 13.496 / 1.470 | 9,7 | 0,0021 | 0 |
| #6 mổ lấy thai (P-002) | toàn bộ | needs_more_info | 5.000.000 | 21.501 / 3.105 | 18,2 | 0,0037 | 1 |
| | RAG | reject | 0 | 19.391 / 2.871 | 15,9 | 0,0034 | 0 |
| #7 băng huyết sau sinh (P-002) | toàn bộ | approve | 4.000.000 | 10.105 / 1.211 | 8,3 | 0,0016 | 0 |
| | RAG | approve | 4.000.000 | 17.316 / 1.464 | 9,8 | 0,0025 | 1 |
| **Tổng** | toàn bộ | | | 61.545 / 8.361 | 50,3 | 0,0103 | 2 |
| **Tổng** | RAG | | | 74.331 / 7.642 | 50,0 | 0,0113 | 3 |

USD chỉ tính Claude. Token embedding của Voyage chưa đếm.

## Đọc thế nào

- **Với hợp đồng ngắn, RAG không rẻ hơn.** Token vào nhiều hơn khoảng 21%: mỗi lượt gọi gửi lại cả
  lịch sử, gồm các điều đã tìm. Thời gian gần bằng nhau. Hợp đồng dài hơn thì chưa đo.
- **Ngoại lệ biến chứng thai sản (#7) được đọc đúng ở cả hai cách:** không loại dòng nào, trích
  Điều 2 và Điều 9.
- **#5 giống nhau:** loại "Suất ăn" theo Điều 13.
- **#6 khác nhau.** RAG loại cả 42 dòng theo Điều 8. Cách toàn bộ chỉ loại 5 dòng chăm sóc trẻ sơ
  sinh và để số "tạm tính" 5.000.000, dễ làm người duyệt hiểu nhầm vì Điều 8 loại cả ca sinh.
- **Một lần chạy chưa đủ** để kết luận cách nào đúng hơn. Việc đó thuộc bài 20.

## Vấn đề thấy được

- **Trích dẫn cho dòng được chi trả.** 4 trên 8 lần chạy, model ghi `item_ids` cho các dòng không bị
  loại, bị `check_proposal` từ chối rồi phải làm lại.
- **Gửi quá 6 câu tìm.** #4 (RAG) gửi 8 câu trong một lần, bị từ chối rồi gửi lại 6 câu.
- **Không kiểm được thời gian chờ.** Bảng `policy` không có ngày hiệu lực, nên Điều 9 và 10 (P-001)
  không đối chiếu được. Model xử lý không nhất quán: #4 lúc đòi bổ sung, lúc vẫn đề xuất duyệt.
  Code chưa chặn trường hợp này.
