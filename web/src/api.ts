// Mọi lời gọi backend đi qua file này, nên key chỉ được gắn ở một chỗ.
//
// KHÁI NIỆM: sessionStorage để giữ API key
// - Là gì: giống localStorage nhưng mất khi đóng tab.
// - Mạnh: key không nằm lại trên máy. Yếu: script chèn vào trang (XSS) vẫn đọc được; hệ thống
//   thật dùng đăng nhập và cookie HttpOnly.
// - Vì sao không dùng biến VITE_: giá trị đó được chép thẳng vào file JavaScript gửi cho mọi người.
import type { Claim, ClaimPatch, ClaimRow } from "./types";

const KEY = "claimlens-api-key";

export const getKey = () => sessionStorage.getItem(KEY);
export const setKey = (key: string) => sessionStorage.setItem(KEY, key);
export const clearKey = () => sessionStorage.removeItem(KEY);

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

// FastAPI trả {"detail": "..."}; riêng lỗi 422 thì detail là một mảng.
export function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => `${item.loc?.at(-1) ?? "?"}: ${item.msg}`)
      .join("; ");
  }
  return `Lỗi ${status}`;
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("x-api-key", getKey() ?? "");
  const response = await fetch(`/api${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, errorMessage(body, response.status));
  }
  return response;
}

const json = <T>(path: string, init?: RequestInit) =>
  request(path, init).then((response) => response.json() as Promise<T>);

const sendJson = <T>(path: string, method: string, body: unknown) =>
  json<T>(path, {
    method,
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });

export const listClaims = () => json<ClaimRow[]>("/claims");
export const getClaim = (id: number) => json<Claim>(`/claims/${id}`);
export const getFile = (id: number) => request(`/claims/${id}/file`).then((r) => r.blob());
export const patchClaim = (id: number, patch: ClaimPatch) =>
  sendJson<Claim>(`/claims/${id}`, "PATCH", patch);
export const decideClaim = (id: number, decision: "approved" | "rejected", note: string) =>
  sendJson<Claim>(`/claims/${id}/decision`, "POST", { decision, note: note.trim() || null });

export function uploadClaim(file: File, policyId: string) {
  // FormData: trình duyệt tự đặt content-type multipart kèm boundary, đừng đặt tay.
  const form = new FormData();
  form.set("file", file);
  if (policyId) form.set("policy_id", policyId);
  return json<ClaimRow>("/claims", { method: "POST", body: form });
}
