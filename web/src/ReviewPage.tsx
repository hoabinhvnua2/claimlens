// KHÁI NIỆM: polling
// - Là gì: hỏi lại server sau mỗi khoảng thời gian cho tới khi xong việc.
// - Mạnh: đơn giản, backend không cần gì thêm. Yếu: tốn request và trễ tối đa một chu kỳ; muốn
//   nhận ngay thì dùng Server-Sent Events hoặc WebSocket.
import { useEffect, useState } from "react";
import { ApiError, getClaim } from "./api";
import { ClaimForm } from "./ClaimForm";
import { DocumentView } from "./DocumentView";
import { isPending, messageOf, STATUS_LABELS } from "./format";
import type { Claim } from "./types";

const POLL_MS = 1500;

interface Props {
  id: number;
  onBack: () => void;
  onUnauthorized: () => void;
}

export function ReviewPage({ id, onBack, onUnauthorized }: Props) {
  const [claim, setClaim] = useState<Claim | null>(null);
  const [error, setError] = useState("");

  const fail = (reason: unknown) => {
    if (reason instanceof ApiError && reason.status === 401) onUnauthorized();
    else setError(messageOf(reason));
  };

  useEffect(() => {
    getClaim(id).then(setClaim, fail);
  }, [id]);

  // Mỗi lần claim đổi, nếu AI còn đang xử lý thì hẹn hỏi lại MỘT lần. Đọc xong là tự dừng.
  useEffect(() => {
    if (!claim || !isPending(claim.status)) return;
    const timer = setTimeout(() => getClaim(id).then(setClaim, fail), POLL_MS);
    return () => clearTimeout(timer);
  }, [id, claim]);

  return (
    <>
      <div className="toolbar">
        <button onClick={onBack}>← Danh sách</button>
        {claim && (
          <strong>
            Hồ sơ #{claim.id} ({claim.policy_id ?? "không có hợp đồng"}):{" "}
            {STATUS_LABELS[claim.status]}
          </strong>
        )}
      </div>
      {error && <p className="error">{error}</p>}
      {claim && (
        <div className="split">
          <section>
            <DocumentView claimId={id} />
          </section>
          <section>
            {isPending(claim.status) ? (
              <p>AI đang đọc hồ sơ...</p>
            ) : (
              // key theo status: đọc xong hoặc duyệt xong thì form được tạo lại từ dữ liệu mới.
              <ClaimForm
                key={claim.status}
                claim={claim}
                onChange={setClaim}
                onUnauthorized={onUnauthorized}
              />
            )}
          </section>
        </div>
      )}
    </>
  );
}
