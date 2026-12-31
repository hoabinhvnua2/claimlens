// Phải khớp với các schema trả ra trong api/src/claimlens/models.py. Sửa bên đó thì sửa ở đây.
// (Dự án lớn hơn thì sinh kiểu tự động từ /openapi.json.)
export type Status =
  | "uploaded"
  | "extracting"
  | "needs_review"
  | "approved"
  | "rejected"
  | "failed";

export interface ClaimRow {
  id: number;
  policy_id: string | null;
  status: Status;
  hospital: string | null;
  total_vnd: number | null;
  warnings: string[];
  created_at: string;
}

export interface ClaimPage {
  items: ClaimRow[];
  total: number;
  counts: Partial<Record<Status, number>>;
}

export interface Proposal {
  recommendation: "approve" | "reject" | "needs_more_info";
  reason: string;
  payout_vnd: number | null;
  excluded: { description: string; amount_vnd: number; articles: number[] }[];
  clauses: { article: number; title: string }[]; // mọi Điều AI đã trích
  note_claim_ids: number[]; // hồ sơ có ghi chú mà AI đã dựa vào
  steps: { tool: string; ok: boolean }[];
  at: string;
  outdated: boolean; // hồ sơ đã sửa sau khi AI đánh giá
}

export interface Claim extends ClaimRow {
  admission_date: string | null;
  discharge_date: string | null;
  diagnosis: string | null;
  patient_name: string | null; // đã che, ví dụ "N*** V*** A***"
  decision: { actor: string; at: string; note: string | null } | null;
  proposal: Proposal | null;
  line_items: { description: string; amount_vnd: number }[];
  version: number; // gửi lại khi sửa hoặc quyết định, để server biết mình đang nhìn bản nào
}

// Các trường sửa được của PATCH /claims/{id}. Hàm patchClaim gửi kèm version.
export interface ClaimPatch {
  patient_name?: string;
  hospital?: string | null;
  admission_date?: string | null;
  discharge_date?: string | null;
  diagnosis?: string | null;
  total_vnd?: number | null;
}
