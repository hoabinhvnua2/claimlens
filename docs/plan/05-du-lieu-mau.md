# Bài 05. Dữ liệu mẫu

**Mục tiêu:** có 8 hồ sơ giả và đáp án đúng. Không có nó thì không đo được AI.

## Kiến thức

Đáp án (ground truth) phải được định nghĩa từ trước và do người kiểm tra. Sinh PDF từ cùng một dữ liệu với đáp án để hai bên không lệch.

## Bộ hồ sơ

| File | Tình huống |
| --- | --- |
| hoso_01 | Sạch, tổng 10.350.000, P-001 |
| hoso_02 | Ghi tổng 6.800.000 nhưng các dòng cộng ra 6.080.000 |
| hoso_03 | Chưa ra viện |
| hoso_04 | Ngày ra viện trước ngày vào viện |
| hoso_05 | Sinh con, 42 dòng chi phí, P-002 |
| hoso_06 | Thiếu tên người bệnh |
| hoso_07 | Bản chụp (ảnh nghiêng, mờ nhẹ) |
| hoso_08 | BHYT trả một phần: tổng 14.750.000, người bệnh trả 4.950.000 |

## Các bước

1. Viết `scripts/make_samples.py` (thư viện đề xuất: `reportlab`, font hỗ trợ tiếng Việt).
2. Sinh `samples/hoso_XX.pdf`, `samples/expected/hoso_XX.json`, `samples/manifest.json` (gồm `file`, `expected`, `expected_warnings`).
3. **Mở từng PDF và đối chiếu tay với đáp án.**

Chỉ dùng tên, bệnh viện hư cấu.

## Xong khi

- [ ] 8 file, 8 đáp án, bạn đã soát từng cái

## Câu hỏi ôn

1. Bộ mẫu do chính mình sinh ra có điểm yếu gì so với hồ sơ thật?
