# Bài 16. Embedding và pgvector

**Mục tiêu:** tìm được điều khoản hợp đồng theo nghĩa, không chỉ theo từ khóa.
**Làm sau:** bài 09.

## Kiến thức

Embedding, cosine distance, chunking, index (HNSW). Anthropic không có model embedding riêng; dự án dùng Voyage AI. Đọc tài liệu hiện hành để chọn model, số chiều và xem giá trước khi gọi.

## Các bước

1. Viết bộ điều khoản giả bằng tiếng Việt cho P-001 và P-002, vài chục trang: định nghĩa, quyền lợi, loại trừ, thời gian chờ. Cố ý có điều khoản gần giống nhau và điều khoản ngoại lệ của loại trừ.
2. Thử nghiệm trước khi lưu: embed 10 câu, tự tính độ tương đồng và xem câu nào gần nhau.
3. Cắt điều khoản thành đoạn. Bắt đầu theo từng điều, giữ số điều và tiêu đề trong mỗi đoạn.
4. Bảng `policy_chunk` (hợp đồng, số điều, nội dung, vector) và migration. Migration phải tự thêm `CREATE EXTENSION vector`.
5. `embeddings.py` là nơi duy nhất tạo client Voyage; key lấy từ `Settings`. Test dùng client giả.
6. `scripts/index_policies.py`, chạy lại không bị trùng.
7. Hàm `search_policy(policy_id, query, k)`: **luôn lọc theo hợp đồng** trước khi xếp theo độ gần.

## Lưu ý

Test đã chạy trên PostgreSQL (`tests/conftest.py`), dựng bảng bằng migration. Vì vậy quên `CREATE EXTENSION vector` trong migration thì test sẽ báo ngay.

## Xong khi

- [ ] Hỏi "sinh mổ có được trả không" trả về đúng điều khoản dù không trùng từ
- [ ] Tìm trong P-001 không bao giờ ra đoạn của P-002

## Câu hỏi ôn

1. Đoạn quá ngắn và quá dài thì hỏng theo cách nào?
2. Khi nào cần index HNSW, và nó đánh đổi điều gì?
3. Đổi model embedding thì phải làm gì với dữ liệu cũ?
