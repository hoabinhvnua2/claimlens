import { Link, useSearchParams } from "react-router";
import { PAGE_SIZE } from "../api";
import { Pagination } from "../components/Pagination";
import { StatusBadge } from "../components/StatusBadge";
import { dateTime, messageOf, money, STATUS_LABELS } from "../format";
import { useClaims } from "../queries";
import type { Status } from "../types";
import { UploadCard } from "./UploadCard";

export function ClaimListPage() {
  // Bộ lọc và số trang nằm trên URL (?status=...&page=...): Back hoặc tải lại vẫn giữ nguyên.
  const [params, setParams] = useSearchParams();
  const filter = params.get("status") as Status | null;
  const page = Math.max(1, Number(params.get("page")) || 1);
  const { data, error, isPending } = useClaims(filter, page);
  const shown = data?.items ?? [];
  const counts = data?.counts ?? {};
  const all = Object.values(counts).reduce((sum, count) => sum + count, 0);

  const tabs: [Status | null, string][] = [
    [null, "Tất cả"],
    ...(Object.entries(STATUS_LABELS) as [Status, string][]),
  ];

  // Đổi tab thì về trang 1: không ghi page lên URL.
  const show = (status: Status | null, nextPage = 1) =>
    setParams({
      ...(status && { status }),
      ...(nextPage > 1 && { page: String(nextPage) }),
    });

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
            onClick={() => show(status)}
          >
            {label}
            <span className="count">
              {status ? (counts[status] ?? 0) : all}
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

      {data && (
        <Pagination
          page={page}
          pageSize={PAGE_SIZE}
          total={data.total}
          onChange={(next) => show(filter, next)}
        />
      )}
    </>
  );
}
