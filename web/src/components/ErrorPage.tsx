import { Link, useRouteError } from "react-router";
import { messageOf } from "../format";

export function ErrorPage() {
  return (
    <main className="page">
      <div className="card empty">
        <h1>Có lỗi xảy ra</h1>
        <p className="muted">{messageOf(useRouteError())}</p>
        <a href="/">Về danh sách</a>
      </div>
    </main>
  );
}

export const NotFound = () => (
  <div className="card empty">
    <h1>Không tìm thấy trang</h1>
    <Link to="/">Về danh sách</Link>
  </div>
);
