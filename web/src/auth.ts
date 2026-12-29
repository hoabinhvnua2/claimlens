// KHÁI NIỆM: sessionStorage để giữ API key
// - Là gì: giống localStorage nhưng mất khi đóng tab.
// - Mạnh: key không nằm lại trên máy. Yếu: script chèn vào trang (XSS) vẫn đọc được; hệ thống
//   thật dùng đăng nhập và cookie HttpOnly.
// - Vì sao không dùng biến VITE_: giá trị đó được chép thẳng vào file JavaScript gửi cho mọi người.
//
// KHÁI NIỆM: useSyncExternalStore
// - Là gì: hook để React theo dõi một giá trị nằm NGOÀI React (ở đây là sessionStorage).
// - Vì sao ở đây: api.ts gặp 401 thì xóa key, và giao diện tự chuyển về màn hình đăng nhập mà
//   không phải truyền callback qua từng component.
import { useSyncExternalStore } from "react";

const KEY = "claimlens-api-key";
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const getKey = () => sessionStorage.getItem(KEY);

export function setKey(key: string | null) {
  if (key === null) sessionStorage.removeItem(KEY);
  else sessionStorage.setItem(KEY, key);
  listeners.forEach((listener) => listener());
}

export const useApiKey = () => useSyncExternalStore(subscribe, getKey);
