# Bài 02. API và database trên Docker

**Mục tiêu:** API FastAPI và PostgreSQL chạy bằng `docker compose up`, cấu trúc bảng quản lý bằng migration.
Tham khảo: `notes/fastapi.md`, Bước 1 đến 4 và 13.

## Kiến thức

| Bên này | Tương đương bên NestJS |
| --- | --- |
| `APIRouter` | module, controller |
| Pydantic model | DTO |
| `Depends` | inject provider |
| `/docs` | Swagger, có sẵn |
| SQLModel | Prisma, TypeORM |
| Alembic | `prisma migrate` |

Mỗi request một session; `commit()` mới ghi xuống database.

## Phần A. API chạy trên máy

1. `uv add "fastapi[standard]" pydantic-settings` và `uv add --dev pytest ruff mypy`
2. `main.py` với `GET /health`. Bỏ hàm "Hello" và `[project.scripts]`.
3. `uv run fastapi dev src/claimlens/main.py`, mở `/docs`.
4. `tests/test_health.py` dùng `TestClient`.

## Phần B. Đóng gói bằng Docker

1. `api/Dockerfile` và `api/.dockerignore`.
2. `compose.yaml` ở gốc, lúc đầu chỉ có service `api`. Hiểu: image, container, port, volume.
3. Thêm service `db` (`pgvector/pgvector:0.8.7-pg18`), healthcheck, named volume gắn vào `/var/lib/postgresql`.
4. `.env` và `.env.example`. Trong container, host của database là `db`.

## Phần C. Database

1. Vào `docker compose exec db psql -U postgres -d claimlens`, tự viết `CREATE TABLE`, `INSERT`, `SELECT`, `JOIN` trên bảng nháp rồi xóa.
2. `config.py` với class `Settings`.
3. `uv add sqlmodel "psycopg[binary]" alembic`
4. `db.py` (engine, session), `deps.py` (`SessionDep`).
5. `models.py`: `Policy`, `Claim`, `LineItem`, `AuditLog`. Tiền là `int` VND.
6. `alembic init migrations`, nối với `Settings`, sinh migration, **đọc file sinh ra**, rồi `upgrade head`.
7. `scripts/seed_policies.py`, chạy lại không bị trùng:

| id | khấu trừ | chi trả | hạn mức năm | đã dùng | loại trừ |
| --- | --- | --- | --- | --- | --- |
| P-001 | 500.000 | 80% | 50.000.000 | 0 | Giường dịch vụ theo yêu cầu, Suất ăn, Giấy tờ hành chính |
| P-002 | 0 | 100% | 20.000.000 | 15.000.000 | Thai sản và sinh con |

## Tự làm

Thêm `POST /echo` nhận `amount_vnd: int` không âm. Gửi chuỗi, số âm, thiếu trường và đọc lỗi 422. Xong thì xóa.

## Xong khi

- [ ] `pytest`, `ruff check`, `mypy src` đều sạch
- [ ] `docker compose up` rồi `GET /health` trả `ok`
- [ ] Database trống chạy `upgrade head` ra đủ 4 bảng
- [ ] `docker compose down` rồi `up` lại, dữ liệu còn

## Câu hỏi ôn

1. Ai trả lỗi 422, và hàm của bạn có chạy không?
2. Image khác container thế nào?
3. Vì sao trong container không dùng được `localhost` để gọi database?
4. Vì sao `create_all` không thay được migration?
