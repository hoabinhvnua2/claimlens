import { Link } from "react-router";
import { assessClaim } from "../api";
import { dateTime, messageOf, money } from "../format";
import { useClaimMutation } from "../queries";
import type { Claim, Proposal } from "../types";

const LABELS: Record<Proposal["recommendation"], string> = {
  approve: "Đề xuất duyệt",
  reject: "Đề xuất từ chối",
  needs_more_info: "Cần bổ sung thông tin",
};

interface Props {
  claim: Claim;
  blocked: boolean; // còn thay đổi chưa lưu: AI chỉ đọc được bản đã lưu
  onRefused: () => void;
}

export function ProposalPanel({ claim, blocked, onRefused }: Props) {
  const assess = useClaimMutation(claim.id, () => assessClaim(claim.id), onRefused);
  const { proposal } = claim;
  const canRun = claim.status === "needs_review";
  if (!canRun && !proposal) return null;

  const clauses = proposal?.clauses ?? [];
  const clauseName = (article: number) => {
    const title = clauses.find((clause) => clause.article === article)?.title;
    return title ? `Điều ${article}. ${title}` : `Điều ${article}`;
  };
  // Điều không gắn với dòng nào, ví dụ từ chối vì thời gian chờ: vẫn phải cho người duyệt thấy.
  const general = clauses.filter(
    (clause) => !proposal?.excluded.some((item) => item.articles.includes(clause.article)),
  );

  return (
    <section className="card">
      <h2>Đề xuất của AI</h2>
      <p className="muted">Chỉ để tham khảo. Người duyệt mới là người quyết định.</p>

      {proposal && (
        <>
          {proposal.outdated && (
            <p className="alert warning">
              Hồ sơ đã được sửa sau khi AI đánh giá. Đề xuất dưới đây có thể không còn đúng.
            </p>
          )}
          <p>
            <strong className={`recommendation ${proposal.recommendation}`}>
              {LABELS[proposal.recommendation]}
            </strong>{" "}
            <span className="muted">{dateTime(proposal.at)}</span>
          </p>
          <p className="reason">{proposal.reason}</p>
          {proposal.payout_vnd !== null && (
            <p>
              {proposal.recommendation === "approve" ? "Số tiền chi trả" : "Số tiền tạm tính"}:{" "}
              <strong>{money(proposal.payout_vnd)}</strong>
            </p>
          )}
          {proposal.excluded.length > 0 && (
            <>
              <p>Dòng bị loại trừ:</p>
              <ul>
                {proposal.excluded.map((item, index) => (
                  // Hai dòng có thể trùng cả tên lẫn số tiền, nên key là vị trí. Danh sách
                  // không đổi thứ tự nên dùng vị trí là an toàn.
                  <li key={index}>
                    {item.description}: {money(item.amount_vnd)}
                    {item.articles.length > 0 && (
                      <div className="muted">{item.articles.map(clauseName).join("; ")}</div>
                    )}
                  </li>
                ))}
              </ul>
            </>
          )}
          {general.length > 0 && (
            <>
              <p>{proposal.excluded.length > 0 ? "Căn cứ khác:" : "Căn cứ:"}</p>
              <ul>
                {general.map((clause) => (
                  <li key={clause.article}>{clauseName(clause.article)}</li>
                ))}
              </ul>
            </>
          )}
          {proposal.note_claim_ids.length > 0 && (
            <p>
              Có dựa vào ghi chú của hồ sơ:{" "}
              {proposal.note_claim_ids.map((id) => (
                <span key={id}>
                  <Link to={`/claims/${id}`}>#{id}</Link>{" "}
                </span>
              ))}
            </p>
          )}
          {/* details/summary: khối mở/đóng có sẵn của HTML, không cần state. */}
          <details>
            <summary>Các bước AI đã làm ({proposal.steps.length})</summary>
            <ol>
              {proposal.steps.map((step, index) => (
                <li key={index}>
                  {step.tool}
                  {!step.ok && " (bị từ chối)"}
                </li>
              ))}
            </ol>
          </details>
        </>
      )}

      {assess.error && <p className="alert error">{messageOf(assess.error)}</p>}
      {canRun && (
        <div className="actions">
          {blocked && <span className="muted">Lưu thay đổi trước khi đánh giá.</span>}
          <button
            className="btn primary"
            disabled={blocked || assess.isPending}
            onClick={() => assess.mutate()}
          >
            {assess.isPending ? "AI đang đánh giá..." : proposal ? "Đánh giá lại" : "Đánh giá bằng AI"}
          </button>
        </div>
      )}
    </section>
  );
}
