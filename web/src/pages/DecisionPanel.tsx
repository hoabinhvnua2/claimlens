import { useRef, useState } from "react";
import { decideClaim } from "../api";
import { dateTime, messageOf } from "../format";
import { useClaimMutation } from "../queries";
import type { Claim } from "../types";

type Decision = "approved" | "rejected";

// Nhấp đúp vào "Duyệt" hoặc "Từ chối": nút "Xác nhận" hiện ra ngay dưới con trỏ và nhận cú nhấp
// thứ hai. 500 ms là thời gian nhấp đúp mặc định của Windows. Đổi chỗ nút không đủ, vì hai nút ban
// đầu nằm cạnh nhau: tránh được nút này thì "Xác nhận" lại nằm đè lên nút kia.
const DOUBLE_CLICK_MS = 500;

interface Props {
  claim: Claim;
  note: string;
  onNoteChange: (note: string) => void;
  blocked: boolean;
  onRefused: () => void;
}

export function DecisionPanel({ claim, note, onNoteChange, blocked, onRefused }: Props) {
  // Quyết định không hoàn tác được, nên bấm một lần chỉ chọn, bấm xác nhận mới gửi.
  const [confirming, setConfirming] = useState<Decision | null>(null);
  const askedAt = useRef(0); // lúc bước xác nhận hiện ra; không vẽ lên màn hình nên dùng ref
  const decide = useClaimMutation(
    claim.id,
    (decision: Decision) => decideClaim(claim, decision, note),
    onRefused,
  );

  function ask(decision: Decision) {
    askedAt.current = performance.now();
    setConfirming(decision);
  }

  function confirm(decision: Decision) {
    if (performance.now() - askedAt.current < DOUBLE_CLICK_MS) return;
    // Lỗi thì quay về bước chọn: hồ sơ có thể vừa đổi, phải xem lại trước khi xác nhận.
    decide.mutate(decision, { onError: () => setConfirming(null) });
  }

  if (claim.decision) {
    return (
      <div className={`card decision ${claim.status}`}>
        <strong>
          {claim.status === "approved" ? "Đã duyệt" : "Đã từ chối"} bởi {claim.decision.actor}
        </strong>
        <span className="muted">{dateTime(claim.decision.at)}</span>
        <p>{claim.decision.note ?? "Không có ghi chú."}</p>
      </div>
    );
  }
  if (claim.status !== "needs_review") return null;

  return (
    <div className="card">
      <h2>Quyết định</h2>
      <label className="field">
        Ghi chú (không bắt buộc)
        <textarea
          rows={3}
          value={note}
          maxLength={500}
          onChange={(e) => onNoteChange(e.target.value)}
        />
      </label>
      {blocked && <p className="muted">Lưu hoặc hoàn tác thay đổi trước khi quyết định.</p>}
      {decide.error && <p className="alert error">{messageOf(decide.error)}</p>}
      {confirming && !blocked ? (
        <div className="actions">
          <span>
            {confirming === "approved" ? "Duyệt" : "Từ chối"} hồ sơ này? Không hoàn tác được.
          </span>
          <button className="btn" onClick={() => setConfirming(null)}>
            Hủy
          </button>
          <button
            className={confirming === "approved" ? "btn success" : "btn danger"}
            disabled={decide.isPending}
            onClick={() => confirm(confirming)}
          >
            Xác nhận
          </button>
        </div>
      ) : (
        <div className="actions">
          <button
            className="btn danger"
            disabled={blocked}
            onClick={() => ask("rejected")}
          >
            Từ chối
          </button>
          <button
            className="btn success"
            disabled={blocked}
            onClick={() => ask("approved")}
          >
            Duyệt
          </button>
        </div>
      )}
    </div>
  );
}
