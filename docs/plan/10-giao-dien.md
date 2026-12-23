# Bài 10. Màn hình duyệt

**Mục tiêu:** người duyệt xem giấy cạnh dữ liệu, sửa, rồi quyết định. Phần này bạn tự quyết cách chia component.

## Các bước

1. Tạo app Vite React TypeScript trong `web/`, proxy `/api` sang backend.
2. Trang danh sách lọc theo trạng thái; trang duyệt chia đôi.
3. Tải file bằng `fetch` kèm key rồi `URL.createObjectURL`, vì `<iframe>` không gửi được header.
4. Poll khi đang `uploaded`/`extracting`, rồi dừng.
5. Form chỉ gửi trường đã sửa; hiện cảnh báo và lỗi server; khóa nút khi đã quyết định.
6. Key nhập tay, giữ trong `sessionStorage`, không đặt vào `VITE_`.

## Xong khi

- [ ] Tải `hoso_02`, thấy cảnh báo, sửa, cảnh báo mất, duyệt, nút bị khóa

## Câu hỏi ôn

1. Vì sao biến `VITE_` không giữ được bí mật?
