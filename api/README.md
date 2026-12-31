# ClaimLens API

Backend viết bằng FastAPI, dữ liệu nằm trong PostgreSQL.

## Thư mục

```text
api/
├── src/claimlens/     code của ứng dụng
├── migrations/        lịch sử thay đổi cấu trúc database
├── scripts/           lệnh chạy tay, không thuộc server
├── tests/             test
├── Dockerfile         cách đóng gói API thành image
├── .dockerignore      file không đưa vào image
├── alembic.ini        cấu hình Alembic
├── pyproject.toml     thông tin dự án và thư viện (như package.json)
├── uv.lock            phiên bản chính xác đã cài (như pnpm-lock.yaml)
└── .python-version    phiên bản Python (như .nvmrc)
```

`.venv/` (như `node_modules/`) và các thư mục `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache` do công cụ tự tạo. Không sửa, không commit.

### `src/claimlens/`

| File | Làm gì | Gần giống bên NestJS |
| --- | --- | --- |
| `main.py`, `routers/claims.py` | tạo app, các route | `main.ts`, controller |
| `config.py`, `db.py`, `deps.py` | cấu hình, session, thứ được "tiêm" vào route | `@nestjs/config`, provider |
| `models.py`, `schemas.py` | bảng database, khuôn dữ liệu | entity, DTO |
| `auth.py`, `masking.py`, `request_log.py` | khóa người duyệt, che tên, log | guard, interceptor |
| `ai.py`, `extraction.py` | gọi Claude, đọc hồ sơ | service |
| `rules.py` | luật kiểm tra hồ sơ, hàm thuần | |
| `embeddings.py`, `retrieval.py`, `hybrid.py`, `rerank.py` | tìm điều khoản | |
| `tools.py`, `agent.py` | hàm tra cứu và tính tiền, vòng lặp agent | |
| `memory.py` | ghi chú cũ của cùng bệnh viện cho agent | |
| `mcp_server.py` | tool chỉ đọc cho Claude Desktop | |
| `evaluation.py`, `agent_eval.py`, `judge.py` | đo độ chính xác | |

Thư mục `src/` giúp test import đúng package đã cài, giống cách code được dùng khi chạy thật.

### `migrations/`

| File | Làm gì |
| --- | --- |
| `versions/` | mỗi file là một lần đổi cấu trúc, có `upgrade()` và `downgrade()`. **Phải commit.** |
| `env.py` | cho Alembic biết database ở đâu và có những bảng nào |
| `script.py.mako` | khuôn để sinh file mới trong `versions/` |

### `scripts/`

Lệnh chạy tay: nạp hợp đồng, index điều khoản, tạo hồ sơ mẫu và các script đo. Script gọi API tốn
tiền đều đòi `--yes`.

### `tests/`

Test đụng database chạy trên PostgreSQL thật, trong database riêng `claimlens_test` (xóa và tạo lại
mỗi lần chạy bằng migration). Mỗi test được rollback. Test bị chặn gọi ra mạng. Cần bật database
trước: `docker compose up -d db`.

## Một request đi qua đâu

`main.py` → `routers/claims.py` (route) → `deps.py` (mở session) → `db.py` (engine) → PostgreSQL.

## Lệnh

Chạy ở thư mục gốc của repo, sau khi đã copy `.env.example` thành `.env`:

```bash
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python scripts/seed_policies.py
```

API: http://127.0.0.1:8000/docs

Trong thư mục `api/`:

```bash
uv sync
uv run pytest
uv run ruff check .
uv run mypy src
```
