// KHÁI NIỆM: proxy của Vite dev server
// - Là gì: request tới /api/... được Vite chuyển tiếp sang backend, bỏ chữ /api.
// - Mạnh: trình duyệt thấy cùng một origin nên backend không cần bật CORS.
//   Yếu: chỉ có khi chạy dev; bản build phải cấu hình reverse proxy (nginx...) tương đương.
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        // API_TARGET không có tiền tố VITE_ nên chỉ máy chạy Vite thấy, không lọt vào code web.
        target: process.env.API_TARGET ?? "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
