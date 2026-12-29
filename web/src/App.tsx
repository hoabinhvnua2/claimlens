import { useState, type FormEvent } from "react";
import { clearKey, getKey, setKey } from "./api";
import { ClaimList } from "./ClaimList";
import { ReviewPage } from "./ReviewPage";

export function App() {
  const [signedIn, setSignedIn] = useState(() => getKey() !== null);
  // Chỉ có hai màn hình nên một biến state là đủ, chưa cần router.
  // Đổi lại: không có URL riêng cho từng hồ sơ, tải lại trang sẽ về danh sách.
  const [openId, setOpenId] = useState<number | null>(null);

  // Server trả 401 thì quên key và hỏi lại.
  const signOut = () => {
    clearKey();
    setSignedIn(false);
    setOpenId(null);
  };

  function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = String(new FormData(event.currentTarget).get("key")).trim();
    if (!key) return;
    setKey(key);
    setSignedIn(true);
  }

  return (
    <>
      <header>
        <h1>ClaimLens</h1>
        {signedIn && <button onClick={signOut}>Đổi key</button>}
      </header>
      <main>
        {!signedIn ? (
          <form className="signin" onSubmit={signIn}>
            <label>
              API key của người duyệt
              <input name="key" type="password" autoComplete="off" />
            </label>
            <button type="submit">Vào</button>
          </form>
        ) : openId === null ? (
          <ClaimList onOpen={setOpenId} onUnauthorized={signOut} />
        ) : (
          // key={openId}: đổi hồ sơ thì React tạo lại cả trang, không dính state của hồ sơ cũ.
          <ReviewPage
            key={openId}
            id={openId}
            onBack={() => setOpenId(null)}
            onUnauthorized={signOut}
          />
        )}
      </main>
    </>
  );
}
