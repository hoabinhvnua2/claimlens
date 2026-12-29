# Bài 13. CI và phát hành

**Mục tiêu:** người lạ clone về chạy được.

## Các bước

1. Rà từng quy tắc trong `CLAUDE.md`: test nào chứng minh? Thiếu thì viết.
2. GitHub Actions chạy `ruff check`, `ruff format --check`, `mypy src`, `pytest`. Loại thư mục migration khỏi Ruff. Test cần PostgreSQL, nên workflow phải khai báo service `pgvector/pgvector` và `TEST_DATABASE_URL`.
3. README: dự án làm gì, cách chạy, bảng độ chính xác thật, giới hạn, GIF.
4. Quét key và dữ liệu riêng trong cả lịch sử commit.
5. Clone sang thư mục mới, làm đúng theo README, rồi mới push.

## Xong khi

- [ ] CI xanh trên GitHub
- [ ] Bản clone mới chạy được theo README

## Câu hỏi ôn

1. Vì sao test không được gọi Claude thật?
