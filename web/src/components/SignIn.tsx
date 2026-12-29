import type { FormEvent } from "react";
import { setKey } from "../auth";

export function SignIn() {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = String(new FormData(event.currentTarget).get("key")).trim();
    if (key) setKey(key);
  }

  return (
    <form className="card signin" onSubmit={submit}>
      <h1>Đăng nhập người duyệt</h1>
      <p className="muted">Nhập API key được cấp. Key chỉ được giữ tới khi bạn đóng tab.</p>
      <label className="field">
        API key
        <input name="key" type="password" autoComplete="off" autoFocus />
      </label>
      <button className="btn primary" type="submit">
        Vào
      </button>
    </form>
  );
}
