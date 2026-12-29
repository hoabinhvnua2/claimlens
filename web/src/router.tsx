// KHÁI NIỆM: React Router (data mode)
// - Là gì: khai báo đường dẫn nào hiện component nào, giống Routes của Angular.
// - Mạnh: URL riêng cho từng màn hình (tải lại, Back, gửi link đều đúng); lỗi được bắt theo route.
//   Yếu: bản build phải cấu hình server trả index.html cho mọi đường dẫn.
import { createBrowserRouter } from "react-router";
import { ErrorPage, NotFound } from "./components/ErrorPage";
import { Layout } from "./components/Layout";
import { ClaimListPage } from "./pages/ClaimListPage";
import { ReviewPage } from "./pages/ReviewPage";

export const router = createBrowserRouter([
  {
    element: <Layout />,
    errorElement: <ErrorPage />,
    children: [
      { path: "/", element: <ClaimListPage /> },
      { path: "/claims/:claimId", element: <ReviewPage /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);
