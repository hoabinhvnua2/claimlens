# Bài 12. MCP server

**Mục tiêu:** Claude Desktop tra được hồ sơ của bạn.

## Các bước

1. Đọc tài liệu MCP Python SDK đúng phiên bản đang cài.
2. `mcp_server.py` gọi lại hàm trong `tools.py`; chỉ tool đọc, tên đã che.
3. Không `print()`; ném `ToolError` để người dùng thấy lý do.
4. Khai báo trong Claude Desktop bằng `uv --directory`.

## Xong khi

- [ ] Hỏi hồ sơ nào chờ duyệt và nhận dữ liệu thật
- [ ] Hỏi hồ sơ số 99, nhận "Không có hồ sơ số 99"

## Câu hỏi ôn

1. MCP khác tool use ở Bài 11 thế nào?
