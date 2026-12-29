import { useEffect } from "react";
import { Link, Outlet } from "react-router";
import { setKey, useApiKey } from "../auth";
import { queryClient } from "../queries";
import { SignIn } from "./SignIn";

export function Layout() {
  const key = useApiKey();

  // Đăng xuất (hoặc 401) thì xóa cache, để người dùng sau không thấy dữ liệu của người trước.
  useEffect(() => {
    if (!key) queryClient.clear();
  }, [key]);

  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          <span className="logo" aria-hidden>
            CL
          </span>
          ClaimLens
        </Link>
        {key && (
          <button className="btn" onClick={() => setKey(null)}>
            Đăng xuất
          </button>
        )}
      </header>
      {/* Chưa có key thì mọi đường dẫn đều hiện đăng nhập; đăng nhập xong ở lại đúng URL đó. */}
      <main className="page">{key ? <Outlet /> : <SignIn />}</main>
    </>
  );
}
