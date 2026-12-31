# Tổng hợp tiến độ ClaimLens

Cập nhật: 31/12/2026. Nội dung từng bài xem ở [README.md](README.md).

✅ đã xong và đã kiểm tra · 🟡 đang làm · ⬜ chưa làm

Dấu ✅ nghĩa là **code đã có và chạy được**, không có nghĩa là đã nắm hết kiến thức. Phần câu hỏi ôn được đánh dấu riêng.

## Nền tảng

### 🟡 Bài 00. Chuẩn bị

- ✅ Repo git, `.gitignore`, commit đầu tiên
- ✅ Chuyển `notes/`, `.claude/`, `CLAUDE.local.md` ra gốc, xóa thư mục kit
- ✅ `uv` và Docker đã cài
- ⬜ Trả lời câu hỏi ôn

### ⬜ Bài 01. Python cho dev TypeScript

- ⬜ 5 bài tập (chưa có thư mục `scratch/`)
- ⬜ Trả lời câu hỏi ôn

### 🟡 Bài 02. API và database trên Docker

- ✅ `GET /health` và test
- ✅ Dockerfile, Docker Compose
- ✅ 4 bảng, migration Alembic, chạy được trên database trống
- ✅ Nạp 2 hợp đồng giả
- ✅ Dữ liệu còn sau khi `down` rồi `up`
- ⬜ Phần tự làm: viết SQL tay, thử `POST /echo`
- ⬜ Trả lời câu hỏi ôn

### ✅ Bài 04. API hồ sơ

- ✅ Bước 1: `GET /claims`, `GET /claims/{id}`
- ✅ Bước 2: `POST /claims` (upload, kiểm tra file)
- ✅ Bước 3: `GET /claims/{id}/file`
- ✅ Bước 4: `PATCH /claims/{id}` và `audit_log`
- ✅ Bước 5: `POST /claims/{id}/decision`
- ✅ Trả lời câu hỏi ôn

## Làm thêm ngoài lộ trình ban đầu

- ✅ Test chạy trên PostgreSQL, có test kiểm tra migration
- ✅ Thêm bài 15 đến 21 (prompt, RAG, eval, vận hành)
- ✅ Quy tắc viết code để học
- ✅ Comment giải thích khái niệm trong code

## Chưa làm, theo thứ tự học

### Chặng 1. Trích xuất

- 🟡 05. Dữ liệu mẫu: đã sinh 8 hồ sơ và đáp án, **chờ bạn soát tay** và trả lời câu hỏi ôn
- 🟡 06. Trích xuất bằng Claude: đã chạy thật, kể cả một lần upload qua API (`hoso_02`), **chờ bạn trả lời câu hỏi ôn**
- 🟡 07. Quy tắc kiểm tra bằng code: xong và có test, **chờ bạn trả lời câu hỏi ôn**

### Chặng 2. Đo và chỉnh

- 🟡 08. Đánh giá độ chính xác: đã đo lần đầu (xem `docs/ket-qua-eval.md`), **chưa so model khác**, chờ bạn trả lời câu hỏi ôn
- ⬜ 15. Prompt engineering
- 🟡 09. Bảo mật: xong và có test, **chờ bạn trả lời câu hỏi ôn**

### Chặng 3. RAG

- 🟡 16. Embedding và pgvector: đã index thật và thử tìm, **chờ bạn trả lời câu hỏi ôn**
- 🟡 17. Đo retrieval: đã đo mốc đầu (`docs/ket-qua-retrieval.md`), **chờ bạn soát bộ câu hỏi**
- 🟡 18. Tìm lai và rerank: đã đo 5 cách, chọn hybrid, **chờ bạn trả lời câu hỏi ôn**

### Chặng 4. Giao diện và agent

- 🟡 10. Màn hình duyệt: đã làm và thử trên trình duyệt, **chờ bạn tải `hoso_02` thật và trả lời câu hỏi ôn**
- 🟡 11. Agent: đã làm, chạy thật `hoso_01`, `02`, `05` (mỗi hồ sơ một lần), **chờ bạn xem khung đề xuất trên trình duyệt và trả lời câu hỏi ôn**
- 🟡 19. RAG trong agent: đã làm và đo (`docs/ket-qua-rag-agent.md`, mỗi ô một lần), **chờ bạn xem khung đề xuất trên trình duyệt và trả lời câu hỏi ôn**
- 🟡 20. Đánh giá agent: đã đo 60 lần và judge (`docs/ket-qua-agent.md`), **chờ bạn soát đáp án và trả lời câu hỏi ôn**

### Chặng 5. Hoàn thiện

- 🟡 12. MCP server: đã thử trong Claude Desktop, hai câu hỏi trả đúng, **chờ bạn trả lời câu hỏi ôn**
- 🟡 13. CI và phát hành: CI xanh trên GitHub (PR #2, 31/12/2026), bản clone mới chạy được API, test và build web theo README; chưa thử index điều khoản và upload thật từ bản clone, **chờ bạn trả lời câu hỏi ôn**
- 🟡 21. Vận hành: đã ghi chi phí và độ trễ, đo prompt caching, có eval hồi quy bắt được prompt hỏng (`docs/ket-qua-agent.md`); `eval.yml` đã chạy trên GitHub (14/15, đạt), **chờ bạn trả lời câu hỏi ôn**
- 🟡 14. Memory: đã làm và đo (`docs/ket-qua-agent.md`), bỏ bản tóm tắt ghi chú cũ, **chờ bạn xem trên trình duyệt và trả lời câu hỏi ôn**
