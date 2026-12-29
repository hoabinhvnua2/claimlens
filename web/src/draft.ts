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

// Chỉ chữ số: "6080000".
const PLAIN = /^\d+$/;
// Có dấu ngăn cách hàng nghìn: "6.080.000", "6,080,000" hoặc "6 080 000".
// \1 nghĩa là "đúng ký tự nhóm 1 đã bắt được", nên mọi dấu ngăn cách phải giống nhau.
const GROUPED = /^\d{1,3}([.,\s])\d{3}(\1\d{3})*$/;
// Phần lẻ bằng 0 ở cuối: ",0", ",00" hoặc ".00". Tiền đồng không có phần lẻ khác 0.
const ZERO_DECIMALS = /[.,]00?$/;
const CURRENCY = /\s*(đ|₫|vnd|vnđ)$/i;

/**
 * Đọc số tiền người duyệt gõ. Trả null khi ô trống, "invalid" khi không chắc là số nào.
 * Không đoán: "6.080.000,00" mà chỉ xóa dấu thì thành 608 triệu, sai 100 lần.
 */
export function parseMoney(text: string): number | null | "invalid" {
  const amount = text.trim().replace(CURRENCY, "");
  if (text.trim() === "") return null;
  for (const candidate of [amount, amount.replace(ZERO_DECIMALS, "")]) {
    if (PLAIN.test(candidate) || GROUPED.test(candidate)) {
      return Number(candidate.replace(/\D/g, ""));
    }
  }
  return "invalid";
}

// Chuỗi rỗng, toàn khoảng trắng và null đều là "không có giá trị".
const clean = (text: string | null) => text?.trim() || null;

/**
 * Server có bản hồ sơ mới trong khi form đang mở (người khác vừa sửa).
 * Ô chưa đụng tới lấy giá trị mới, ô người duyệt đã sửa thì giữ nguyên. Giống git rebase.
 * conflict: có ô mà cả hai bên cùng sửa và ra kết quả khác nhau.
 */
export function rebaseDraft(base: Claim, latest: Claim, draft: Draft) {
  const edited = changedFields(base, draft);
  const before = toDraft(base);
  const merged = toDraft(latest);
  const kept: (keyof Draft)[] = [];
  for (const name of Object.keys(merged) as (keyof Draft)[]) {
    const isEdited = name in edited || (name === "total_vnd" && hasInvalidTotal(base, draft));
    if (!isEdited) continue;
    if (merged[name] !== before[name]) kept.push(name);
    merged[name] = draft[name];
  }
  // Hai bên sửa giống hệt nhau thì không còn là khác biệt, nên không tính là xung đột.
  const remaining = changedFields(latest, merged);
  const conflict = kept.some(
    (name) => name in remaining || (name === "total_vnd" && hasInvalidTotal(latest, merged)),
  );
  return { draft: merged, conflict };
}

/** Ô tổng tiền đã bị sửa thành thứ không đọc được. Giá trị cũ chưa đụng tới thì không báo. */
export const hasInvalidTotal = (claim: Claim, draft: Draft) =>
  draft.total_vnd !== toDraft(claim).total_vnd && parseMoney(draft.total_vnd) === "invalid";

/**
 * Chỉ những trường khác giá trị đang lưu. Ô bị xóa trắng gửi null (xóa giá trị).
 * Số tiền không đọc được thì không nằm trong kết quả; hỏi hasInvalidTotal trước khi lưu.
 */
export function changedFields(claim: Claim, draft: Draft): ClaimPatch {
  const patch: ClaimPatch = {};
  const newName = clean(draft.patient_name);
  if (newName) patch.patient_name = newName;
  for (const name of ["hospital", "admission_date", "discharge_date", "diagnosis"] as const) {
    const value = clean(draft[name]);
    // Làm sạch cả hai phía: AI có thể trả "Bệnh viện A " và đó không phải là người duyệt sửa.
    if (value !== clean(claim[name])) patch[name] = value;
  }
  const total = parseMoney(draft.total_vnd);
  if (total !== "invalid" && total !== claim.total_vnd) patch.total_vnd = total;
  return patch;
}
