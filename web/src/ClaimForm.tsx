import { useState, type FormEvent } from "react";
import { ApiError, decideClaim, patchClaim } from "./api";
import { changedFields, toDraft, type Draft } from "./draft";
import { messageOf, money } from "./format";
import type { Claim } from "./types";

interface Props {
  claim: Claim;
  onChange: (claim: Claim) => void;
  onUnauthorized: () => void;
}

const FIELDS: { name: keyof Draft; label: string; type?: string }[] = [
  { name: "patient_name", label: "Người bệnh" },
  { name: "hospital", label: "Bệnh viện" },
  { name: "admission_date", label: "Ngày vào viện", type: "date" },
  { name: "discharge_date", label: "Ngày ra viện", type: "date" },
  { name: "diagnosis", label: "Chẩn đoán" },
  { name: "total_vnd", label: "Tổng chi phí (đ)" },
];

export function ClaimForm({ claim, onChange, onUnauthorized }: Props) {
  const [draft, setDraft] = useState(() => toDraft(claim));
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Cùng luật với server (server vẫn là nơi quyết định; giao diện chỉ để đỡ bấm nhầm).
  const editable = claim.status === "needs_review" || claim.status === "failed";
  const patch = changedFields(claim, draft);
  const dirty = Object.keys(patch).length > 0;
  const canDecide = claim.status === "needs_review" && !dirty && !busy;
  const lineTotal = claim.line_items.reduce((sum, item) => sum + item.amount_vnd, 0);

  async function send(action: () => Promise<Claim>) {
    setBusy(true);
    setError("");
    try {
      const updated = await action();
      setDraft(toDraft(updated));
      onChange(updated);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) onUnauthorized();
      else setError(messageOf(reason));
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent) {
    event.preventDefault();
    send(() => patchClaim(claim.id, patch));
  }

  return (
    <>
      {claim.status === "failed" && (
        <p className="error">AI không đọc được hồ sơ này. Bạn có thể nhập tay.</p>
      )}
      {claim.warnings.length > 0 && (
        <ul className="warnings">
          {claim.warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      )}

      <form onSubmit={save}>
        {FIELDS.map(({ name, label, type }) => (
          <label key={name}>
            {label}
            <input
              type={type ?? "text"}
              value={draft[name]}
              placeholder={
                name === "patient_name" && claim.patient_name
                  ? `${claim.patient_name} (gõ tên mới để thay)`
                  : undefined
              }
              disabled={!editable || busy}
              onChange={(e) => setDraft({ ...draft, [name]: e.target.value })}
            />
          </label>
        ))}
        <button type="submit" disabled={!editable || !dirty || busy}>
          Lưu thay đổi
        </button>
      </form>

      <table>
        <thead>
          <tr>
            <th>Khoản chi</th>
            <th className="number">Số tiền</th>
          </tr>
        </thead>
        <tbody>
          {claim.line_items.map((item, index) => (
            // Danh sách chỉ đọc, không sắp lại, nên dùng vị trí làm key được.
            <tr key={index}>
              <td>{item.description}</td>
              <td className="number">{money(item.amount_vnd)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th>Tổng các dòng</th>
            <th className="number">{money(lineTotal)}</th>
          </tr>
        </tfoot>
      </table>

      {claim.decision ? (
        <div className="decision">
          <strong>
            {claim.status === "approved" ? "Đã duyệt" : "Đã từ chối"} bởi {claim.decision.actor},{" "}
            {new Date(claim.decision.at).toLocaleString("vi-VN")}
          </strong>
          <p>{claim.decision.note ?? "Không có ghi chú."}</p>
        </div>
      ) : (
        <label>
          Ghi chú quyết định
          <textarea
            value={note}
            maxLength={500}
            disabled={claim.status !== "needs_review"}
            onChange={(e) => setNote(e.target.value)}
          />
        </label>
      )}
      {dirty && <p>Lưu thay đổi trước khi duyệt.</p>}
      {error && <p className="error">{error}</p>}
      <div className="toolbar">
        <button
          disabled={!canDecide}
          onClick={() => send(() => decideClaim(claim.id, "approved", note))}
        >
          Duyệt
        </button>
        <button
          disabled={!canDecide}
          onClick={() => send(() => decideClaim(claim.id, "rejected", note))}
        >
          Từ chối
        </button>
      </div>
    </>
  );
}
