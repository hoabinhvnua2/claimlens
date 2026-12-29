import { useEffect, useState, type FormEvent } from "react";
import { ApiError, listClaims, uploadClaim } from "./api";
import { messageOf, money, STATUS_LABELS } from "./format";
import type { ClaimRow, Status } from "./types";

interface Props {
  onOpen: (id: number) => void;
  onUnauthorized: () => void;
}

export function ClaimList({ onOpen, onUnauthorized }: Props) {
  const [claims, setClaims] = useState<ClaimRow[] | null>(null);
  const [filter, setFilter] = useState<Status | "">("");
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);

  const fail = (reason: unknown) => {
    if (reason instanceof ApiError && reason.status === 401) onUnauthorized();
    else setError(messageOf(reason));
  };

  useEffect(() => {
    listClaims().then(setClaims, fail);
  }, []);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const file = form.get("file") as File;
    if (!file.name) return;
    setUploading(true);
    setError("");
    try {
      const claim = await uploadClaim(file, String(form.get("policy_id")));
      onOpen(claim.id);
    } catch (reason) {
      fail(reason);
      setUploading(false);
    }
  }

  const shown = claims?.filter((claim) => !filter || claim.status === filter);

  return (
    <>
      <form className="toolbar" onSubmit={upload}>
        <input name="file" type="file" accept="application/pdf,image/jpeg,image/png" />
        <select name="policy_id" defaultValue="P-001">
          <option value="">Không có hợp đồng</option>
          <option value="P-001">P-001</option>
          <option value="P-002">P-002</option>
        </select>
        {/* Khóa nút khi đang gửi: mỗi lần tải lên là một lần gọi Claude, tốn tiền. */}
        <button type="submit" disabled={uploading}>
          {uploading ? "Đang tải..." : "Tải hồ sơ lên"}
        </button>
      </form>

      <label className="toolbar">
        Trạng thái
        <select value={filter} onChange={(e) => setFilter(e.target.value as Status | "")}>
          <option value="">Tất cả</option>
          {Object.entries(STATUS_LABELS).map(([status, label]) => (
            <option key={status} value={status}>
              {label}
            </option>
          ))}
        </select>
      </label>

      {error && <p className="error">{error}</p>}
      {!shown ? (
        !error && <p>Đang tải...</p>
      ) : shown.length === 0 ? (
        <p>Không có hồ sơ nào.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Hồ sơ</th>
              <th>Trạng thái</th>
              <th>Bệnh viện</th>
              <th className="number">Tổng</th>
              <th>Cảnh báo</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((claim) => (
              <tr key={claim.id}>
                <td>
                  <button onClick={() => onOpen(claim.id)}>#{claim.id}</button>
                </td>
                <td>{STATUS_LABELS[claim.status]}</td>
                <td>{claim.hospital}</td>
                <td className="number">{money(claim.total_vnd)}</td>
                <td>{claim.warnings.length || ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
