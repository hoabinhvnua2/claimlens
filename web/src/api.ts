// Mọi lời gọi backend đi qua file này, nên key chỉ được gắn ở một chỗ.
import { getKey, setKey } from "./auth";
import type { Claim, ClaimPage, ClaimPatch, ClaimRow, Status } from "./types";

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
    if (response.status === 401) setKey(null); // key sai: quay lại màn hình đăng nhập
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

export const PAGE_SIZE = 20;

export function listClaims(status: Status | null, page: number) {
  const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
  if (status) query.set("status", status);
  return json<ClaimPage>(`/claims?${query}`);
}
export const getClaim = (id: number) => json<Claim>(`/claims/${id}`);
export const getFile = (id: number) => request(`/claims/${id}/file`).then((r) => r.blob());
// Nhận cả claim: version phải là của đúng bản đang hiện trên màn hình (xem models.py).
export const patchClaim = ({ id, version }: Claim, patch: ClaimPatch) =>
  sendJson<Claim>(`/claims/${id}`, "PATCH", { version, ...patch });
// Chạy agent: mất vài giây, trả về hồ sơ kèm đề xuất.
export const assessClaim = (id: number) => json<Claim>(`/claims/${id}/assess`, { method: "POST" });
export const decideClaim = (
  { id, version }: Claim,
  decision: "approved" | "rejected",
  note: string,
) =>
  sendJson<Claim>(`/claims/${id}/decision`, "POST", {
    version,
    decision,
    note: note.trim() || null,
  });

export function uploadClaim(file: File, policyId: string) {
  // FormData: trình duyệt tự đặt content-type multipart kèm boundary, đừng đặt tay.
  const form = new FormData();
  form.set("file", file);
  if (policyId) form.set("policy_id", policyId);
  return json<ClaimRow>("/claims", { method: "POST", body: form });
}
