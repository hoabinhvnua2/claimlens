// Form giữ mọi giá trị dạng chuỗi (đúng như ô input). File này đổi qua lại với dữ liệu API và
// tìm ra trường nào người duyệt thật sự sửa. Tách khỏi React để test được.
import type { Claim, ClaimPatch } from "./types";

export interface Draft {
  patient_name: string;
  hospital: string;
  admission_date: string;
  discharge_date: string;
  diagnosis: string;
  total_vnd: string;
}

export const toDraft = (claim: Claim): Draft => ({
  // API chỉ trả tên đã che. Ô này để trống; chỉ gửi khi người duyệt gõ tên mới.
  patient_name: "",
  hospital: claim.hospital ?? "",
  admission_date: claim.admission_date ?? "",
  discharge_date: claim.discharge_date ?? "",
  diagnosis: claim.diagnosis ?? "",
  total_vnd: claim.total_vnd?.toString() ?? "",
});

// "6.080.000" hoặc "6,080,000" đều thành 6080000.
export const parseMoney = (text: string): number | null => {
  const digits = text.replace(/\D/g, "");
  return digits ? Number(digits) : null;
};

/** Chỉ những trường khác giá trị đang lưu. Ô bị xóa trắng gửi null (xóa giá trị). */
export function changedFields(claim: Claim, draft: Draft): ClaimPatch {
  const patch: ClaimPatch = {};
  if (draft.patient_name.trim()) patch.patient_name = draft.patient_name.trim();
  for (const name of ["hospital", "admission_date", "discharge_date", "diagnosis"] as const) {
    const value = draft[name].trim() || null;
    if (value !== claim[name]) patch[name] = value;
  }
  const total = parseMoney(draft.total_vnd);
  if (total !== claim.total_vnd) patch.total_vnd = total;
  return patch;
}
