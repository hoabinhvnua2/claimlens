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
| `__init__.py` | đánh dấu thư mục là một package, đang để trống | |
| `main.py` | tạo app, khai báo route (hiện có `/health`) | `main.ts` và controller |
| `config.py` | đọc biến môi trường và `.env` | `@nestjs/config` |
| `db.py` | tạo engine và session | cấu hình TypeORM/Prisma |
| `deps.py` | những thứ route được "tiêm" vào, như `SessionDep` | provider |
| `models.py` | định nghĩa 4 bảng: `policy`, `claim`, `line_item`, `audit_log` | entity |

Thư mục `src/` giúp test import đúng package đã cài, giống cách code được dùng khi chạy thật.

### `migrations/`

| File | Làm gì |
| --- | --- |
| `versions/` | mỗi file là một lần đổi cấu trúc, có `upgrade()` và `downgrade()`. **Phải commit.** |
| `env.py` | cho Alembic biết database ở đâu và có những bảng nào |
| `script.py.mako` | khuôn để sinh file mới trong `versions/` |

### `scripts/`

`seed_policies.py` nạp hai hợp đồng giả. Chạy lại nhiều lần không bị trùng.

### `tests/`

`test_health.py` gọi `/health` bằng `TestClient`, không cần bật server.

Test nào đụng database thì chạy trên PostgreSQL thật, trong database riêng `claimlens_test` (xóa và tạo lại mỗi lần chạy bằng migration). Mỗi test được rollback. Cần bật database trước: `docker compose up -d db`.

## Một request đi qua đâu

`main.py` (route) → `deps.py` (mở session) → `db.py` (engine) → PostgreSQL.

`/health` chưa dùng database. Các route hồ sơ ở bài 04 sẽ dùng.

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
