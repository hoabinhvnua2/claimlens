import { useState, type FormEvent } from "react";
import { patchClaim } from "../api";
import { LeaveGuard } from "../components/LeaveGuard";
import { changedFields, hasInvalidTotal, parseMoney, rebaseDraft, toDraft, type Draft } from "../draft";
import { messageOf, money } from "../format";
import { useClaimMutation } from "../queries";
import type { Claim, ClaimPatch } from "../types";
import { DecisionPanel } from "./DecisionPanel";
import { LineItems } from "./LineItems";
import { ProposalPanel } from "./ProposalPanel";

const FIELDS: { name: keyof Draft; label: string; type?: string; wide?: boolean }[] = [
  { name: "patient_name", label: "Người bệnh", wide: true },
  { name: "hospital", label: "Bệnh viện", wide: true },
  { name: "admission_date", label: "Ngày vào viện", type: "date" },
  { name: "discharge_date", label: "Ngày ra viện", type: "date" },
  { name: "diagnosis", label: "Chẩn đoán", wide: true },
  { name: "total_vnd", label: "Tổng chi phí ghi trên giấy (đ)", wide: true },
];

interface Props {
  claim: Claim;
  onRefused: () => void;
}

export function ClaimEditor({ claim, onRefused }: Props) {
  const [draft, setDraft] = useState(() => toDraft(claim));
  // Bản hồ sơ mà draft đang dựa vào. Cache có thể đưa bản cũ trước, bản mới về sau.
  const [base, setBase] = useState(claim);
  const [conflict, setConflict] = useState(false);
  if (claim !== base) {
    // setState ngay khi render: React bỏ kết quả này và render lại luôn, nên màn hình không có
    // lúc nào so draft cũ với hồ sơ mới (dùng useEffect thì sẽ có một nhịp như vậy).
    const rebased = rebaseDraft(base, claim, draft);
    setBase(claim);
    setDraft(rebased.draft);
    setConflict(rebased.conflict);
  }
  // Ghi chú nằm ở đây (không ở DecisionPanel) để rời trang cũng được cảnh báo.
  const [note, setNote] = useState("");
  const save = useClaimMutation(
    claim.id,
    (patch: ClaimPatch) => patchClaim(claim, patch),
    onRefused,
  );

  // Cùng luật với server (server vẫn là nơi quyết định; giao diện chỉ để đỡ bấm nhầm).
  const editable = claim.status === "needs_review" || claim.status === "failed";
  const patch = changedFields(claim, draft);
  const invalidTotal = hasInvalidTotal(claim, draft);
  // Số tiền gõ sai không nằm trong patch nhưng vẫn là thay đổi chưa lưu.
  const dirty = Object.keys(patch).length > 0 || invalidTotal;
  const total = parseMoney(draft.total_vnd);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (invalidTotal) return;
    save.mutate(patch, { onSuccess: resetDraft });
  }

  function resetDraft(saved: Claim) {
    setDraft(toDraft(saved));
    setConflict(false);
  }

  const unsaved = (editable && dirty) || (!claim.decision && note.trim() !== "");
  const decision = (
    <DecisionPanel
      claim={claim}
      note={note}
      onNoteChange={setNote}
      blocked={dirty || save.isPending}
      onRefused={onRefused}
    />
  );

  return (
    <>
      <LeaveGuard when={unsaved} />
      {/* Đã quyết định thì kết quả là điều cần thấy đầu tiên, nên đưa lên trên. */}
      {claim.decision && decision}
      {claim.status === "failed" && (
        <p className="alert error">
          AI không đọc được hồ sơ này. Bạn nhập tay rồi lưu, hồ sơ sẽ chuyển sang chờ duyệt.
        </p>
      )}
      {claim.warnings.length > 0 && (
        <div className="alert warning">
          <strong>Cần kiểm tra</strong>
          <ul>
            {claim.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      <form className="card" onSubmit={submit}>
        <h2>Thông tin đọc được</h2>
        <div className="grid">
          {FIELDS.map(({ name, label, type, wide }) => (
            <label key={name} className={wide ? "field wide" : "field"}>
              {label}
              <input
                type={type ?? "text"}
                inputMode={name === "total_vnd" ? "numeric" : undefined}
                className={
                  name in patch || (name === "total_vnd" && invalidTotal) ? "changed" : undefined
                }
                aria-invalid={name === "total_vnd" && invalidTotal}
                value={draft[name]}
                placeholder={
                  name === "patient_name" && claim.patient_name
                    ? `${claim.patient_name} (gõ tên mới để thay)`
                    : undefined
                }
                disabled={!editable || save.isPending}
                onChange={(e) => setDraft({ ...draft, [name]: e.target.value })}
              />
              {name === "total_vnd" && (
                <span className="muted">
                  {total === "invalid"
                    ? "Số tiền không hợp lệ. Ví dụ đúng: 6.080.000"
                    : money(total)}
                </span>
              )}
            </label>
          ))}
        </div>
        {conflict && dirty && (
          <p className="alert warning">
            Người khác vừa sửa cùng ô với bạn. Lưu sẽ thay giá trị của họ; bấm Hoàn tác để xem.
          </p>
        )}
        {save.error && <p className="alert error">{messageOf(save.error)}</p>}
        {editable && (
          <div className="actions">
            <button
              type="button"
              className="btn"
              disabled={!dirty || save.isPending}
              onClick={() => {
                resetDraft(claim);
                save.reset(); // bỏ luôn thông báo lỗi của lần lưu trước
              }}
            >
              Hoàn tác
            </button>
            <button
              type="submit"
              className="btn primary"
              disabled={!dirty || invalidTotal || save.isPending}
            >
              {save.isPending ? "Đang lưu..." : "Lưu thay đổi"}
            </button>
          </div>
        )}
      </form>

      <LineItems items={claim.line_items} declaredTotal={claim.total_vnd} />
      <ProposalPanel claim={claim} blocked={dirty || save.isPending} onRefused={onRefused} />
      {!claim.decision && decision}
    </>
  );
}
