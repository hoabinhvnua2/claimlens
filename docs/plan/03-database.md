# Bài 03. Database

**Mục tiêu:** dữ liệu nằm trong PostgreSQL, cấu trúc bảng quản lý bằng migration.
Tham khảo: `notes/fastapi.md`, Bước 3, 4, 13.

## Kiến thức

SQLModel giống Prisma/TypeORM, Alembic giống `prisma migrate`. Mỗi request một session; `commit()` mới ghi.

## Các bước

1. Chạy PostgreSQL:

   ```bash
   docker run -d --name claimlens-db -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=claimlens -p 5432:5432 pgvector/pgvector:0.8.7-pg18
   ```
2. Vào `docker exec -it claimlens-db psql -U postgres -d claimlens`, tự viết `CREATE TABLE`, `INSERT`, `SELECT`, `JOIN` trên bảng nháp rồi xóa.
3. `uv add sqlmodel "psycopg[binary]" alembic`
4. `db.py` (engine, session), `deps.py` (`SessionDep`).
5. `models.py`: `Policy`, `Claim`, `LineItem`, `AuditLog`. Tiền là `int` VND.
6. `alembic init migrations`, nối với `Settings`, sinh migration, **đọc file sinh ra**, rồi `upgrade head`.
7. `scripts/seed_policies.py`, chạy lại không bị trùng:

| id | khấu trừ | chi trả | hạn mức năm | đã dùng | loại trừ |
| --- | --- | --- | --- | --- | --- |
| P-001 | 500.000 | 80% | 50.000.000 | 0 | Giường dịch vụ theo yêu cầu, Suất ăn, Giấy tờ hành chính |
| P-002 | 0 | 100% | 20.000.000 | 15.000.000 | Thai sản và sinh con |

## Xong khi

- [ ] Database trống chạy `upgrade head` ra đủ 4 bảng
- [ ] Khởi động lại server, dữ liệu còn

## Câu hỏi ôn

1. Vì sao `create_all` không thay được migration?
2. Alembic xử lý một cột đổi tên thế nào nếu bạn không sửa file?
