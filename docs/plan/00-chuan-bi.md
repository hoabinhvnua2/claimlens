# Bài 00. Chuẩn bị

**Mục tiêu:** có repo git an toàn và hiểu các công cụ sẽ dùng.

## Kiến thức

| Python | Tương đương bên JS |
| --- | --- |
| `uv` | `pnpm` kèm `nvm` |
| `pyproject.toml` | `package.json` |
| `uv.lock` | `pnpm-lock.yaml` |
| `.venv/` | `node_modules/` |
| `uv add x` | `pnpm add x` |
| `uv run x` | `pnpm exec x` |

## Các bước

1. Đưa `CLAUDE.local.md`, `notes/`, `.claude/` từ `claimlens-claude-kit/` ra thư mục gốc. Xóa `CLAUDE.md` cũ trong kit và sửa đường dẫn kit trong `CLAUDE.md` ở gốc.
2. Tạo `.gitignore` ở gốc:

   ```gitignore
   .env
   .env.*
   !.env.example
   data/
   notes/
   CLAUDE.local.md
   .claude/settings.local.json
   node_modules/
   web/dist/
   ```
3. `git init`, rồi `git status`. Đọc danh sách file trước khi `git add`.
4. Trong `api/`: chạy `uv sync`, rồi `uv run claimlens`. Mở `src/claimlens/__init__.py` để hiểu dòng chữ in ra từ đâu.
5. Commit đầu tiên.

## Xong khi

- [ ] `git status` không liệt kê `notes/`, `CLAUDE.local.md`, `.venv/`
- [ ] `git check-ignore -v api/.env` chỉ ra dòng đang chặn
- [ ] `uv run claimlens` in lời chào

## Câu hỏi ôn

1. Vì sao commit `uv.lock` mà không commit `.venv/`?
2. Nếu lỡ commit API key rồi xóa ở commit sau, key đã an toàn chưa?
