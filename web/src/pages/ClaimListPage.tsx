import { Link, useSearchParams } from "react-router";
import { StatusBadge } from "../components/StatusBadge";
import { dateTime, messageOf, money, STATUS_LABELS } from "../format";
import { useClaims } from "../queries";
import type { Status } from "../types";
import { UploadCard } from "./UploadCard";

export function ClaimListPage() {
  const { data: claims, error, isPending } = useClaims();
  // Bộ lọc nằm trên URL (?status=...), nên bấm Back hoặc tải lại vẫn giữ nguyên.
  const [params, setParams] = useSearchParams();
  const filter = params.get("status") as Status | null;
  const shown = claims?.filter((claim) => !filter || claim.status === filter) ?? [];

  const tabs: [Status | null, string][] = [
    [null, "Tất cả"],
    ...(Object.entries(STATUS_LABELS) as [Status, string][]),
  ];

  return (
    <>
      <h1>Hồ sơ bồi thường</h1>
      <UploadCard />

      <nav className="tabs" aria-label="Lọc theo trạng thái">
        {tabs.map(([status, label]) => (
          <button
            key={label}
            className="tab"
            aria-pressed={filter === status}
            onClick={() => setParams(status ? { status } : {})}
          >
            {label}
            <span className="count">
              {claims?.filter((c) => !status || c.status === status).length ?? 0}
            </span>
          </button>
        ))}
      </nav>

      <div className="card flush">
        {error ? (
          <p className="alert error">{messageOf(error)}</p>
        ) : isPending ? (
          <p className="empty muted">Đang tải...</p>
        ) : shown.length === 0 ? (
          <p className="empty muted">Không có hồ sơ nào.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Hồ sơ</th>
                <th>Trạng thái</th>
                <th>Bệnh viện</th>
                <th>Hợp đồng</th>
                <th className="number">Tổng chi phí</th>
                <th>Cảnh báo</th>
                <th>Ngày tải lên</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((claim) => (
                <tr key={claim.id} className="clickable">
                  <td>
                    {/* Link phủ cả dòng bằng CSS, vẫn là link thật (mở tab mới được). */}
                    <Link to={`/claims/${claim.id}`} className="row-link">
                      #{claim.id}
                    </Link>
                  </td>
                  <td>
                    <StatusBadge status={claim.status} />
                  </td>
                  <td>{claim.hospital ?? <span className="muted">Chưa có</span>}</td>
                  <td>{claim.policy_id}</td>
                  <td className="number">{money(claim.total_vnd)}</td>
                  <td>
                    {claim.warnings.length > 0 && (
                      <span className="badge warn">{claim.warnings.length} cảnh báo</span>
                    )}
                  </td>
                  <td className="muted">{dateTime(claim.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
