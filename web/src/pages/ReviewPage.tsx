import { useState } from "react";
import { Link, useParams } from "react-router";
import { StatusBadge } from "../components/StatusBadge";
import { isPending, messageOf } from "../format";
import { useClaim } from "../queries";
import { ClaimEditor } from "./ClaimEditor";
import { DocumentView } from "./DocumentView";

export function ReviewPage() {
  const id = Number(useParams().claimId);
  const { data: claim, error } = useClaim(id);
  // Hồ sơ mà server vừa từ chối thao tác của mình (409). Phải nhớ ở đây: trạng thái đổi thì
  // ClaimEditor được tạo lại và mất hết state, kể cả thông báo lỗi.
  const [refusedId, setRefusedId] = useState<number | null>(null);

  return (
    <>
      <Link to="/" className="back">
        ← Danh sách hồ sơ
      </Link>
      <div className="title">
        <h1>Hồ sơ #{id}</h1>
        {claim && <StatusBadge status={claim.status} />}
        {claim && <span className="muted">Hợp đồng {claim.policy_id ?? "chưa có"}</span>}
      </div>

      {error && <p className="alert error">{messageOf(error)}</p>}
      {/* Còn chờ duyệt thì form tự báo lỗi; chỉ cần câu này khi người khác đã quyết định. */}
      {claim?.decision && refusedId === id && (
        <p className="alert warning" role="alert">
          Thao tác vừa rồi của bạn không được ghi nhận, vì hồ sơ đã được quyết định trước đó.
        </p>
      )}
      {claim && (
        <div className="split">
          <section className="card flush document">
            {/* key: đổi hồ sơ thì tạo lại component, không dính state của hồ sơ trước. */}
            <DocumentView key={id} claimId={id} />
          </section>
          <section className="stack">
            {isPending(claim.status) ? (
              <div className="card empty">
                <div className="spinner" aria-hidden />
                <p>AI đang đọc hồ sơ...</p>
              </div>
            ) : (
              // key theo status: đọc xong hoặc duyệt xong thì form được tạo lại từ dữ liệu mới.
              <ClaimEditor
                key={`${id}-${claim.status}`}
                claim={claim}
                onRefused={() => setRefusedId(id)}
              />
            )}
          </section>
        </div>
      )}
    </>
  );
}
