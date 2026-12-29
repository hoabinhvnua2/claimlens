// KHÁI NIỆM: chặn rời trang khi còn thay đổi chưa lưu, gồm HAI lớp
// - useBlocker (React Router): chặn điều hướng TRONG app, mình tự vẽ hộp thoại.
// - Sự kiện beforeunload: đóng tab, tải lại, gõ URL khác. Trình duyệt hiện hộp thoại của nó và
//   không cho đổi câu chữ.
// - Yếu: không chặn được mọi thứ (đăng xuất, trình duyệt bị tắt ngang). Muốn chắc hơn thì tự lưu
//   bản nháp.
import { useEffect } from "react";
import { useBlocker } from "react-router";

export function LeaveGuard({ when }: { when: boolean }) {
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      when && currentLocation.pathname !== nextLocation.pathname,
  );

  useEffect(() => {
    if (!when) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [when]);

  if (blocker.state !== "blocked") return null;
  return (
    <div className="overlay">
      <div className="card dialog" role="alertdialog" aria-labelledby="leave-title">
        <h2 id="leave-title">Bạn có thay đổi chưa lưu</h2>
        <p className="muted">Rời trang bây giờ sẽ mất những gì vừa sửa hoặc ghi chú.</p>
        <div className="actions">
          <button className="btn" autoFocus onClick={() => blocker.reset()}>
            Ở lại
          </button>
          <button className="btn danger" onClick={() => blocker.proceed()}>
            Bỏ thay đổi
          </button>
        </div>
      </div>
    </div>
  );
}
