# Bài 02. FastAPI cơ bản

**Mục tiêu:** có server chạy, cấu hình đọc từ `.env`, và một test.
Tham khảo: `notes/fastapi.md`, Bước 1 và 2.

## Kiến thức

`APIRouter` giống module/controller, Pydantic model giống DTO, `Depends` giống inject provider, `/docs` là Swagger có sẵn.

## Các bước

1. `uv add "fastapi[standard]" pydantic-settings`
2. `uv add --dev pytest ruff mypy`
3. Viết `main.py` với `GET /health`. Bỏ hàm "Hello" và `[project.scripts]` cũ.
4. `uv run fastapi dev src/claimlens/main.py`, mở `/docs`.
5. Viết `config.py` với class `Settings`; tạo `.env.example` (không chứa key thật).
6. Viết `tests/test_health.py` dùng `TestClient`.

## Tự làm

Thêm `POST /echo` nhận body có `amount_vnd: int` không âm. Gửi chuỗi, số âm, thiếu trường và đọc lỗi 422. Xong thì xóa route này.

## Xong khi

- [ ] `uv run pytest`, `uv run ruff check .`, `uv run mypy src` đều sạch

## Câu hỏi ôn

1. Ai trả lỗi 422, và hàm của bạn có chạy không?
2. `@lru_cache` trên `get_settings` để làm gì?
