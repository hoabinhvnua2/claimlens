interface Props {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
}

export function Pagination({ page, pageSize, total, onChange }: Props) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  // Một trang thì không cần nút. page > pages xảy ra khi gõ tay URL: vẫn hiện để quay về được.
  if (pages === 1 && page === 1) return null;

  return (
    <nav className="pagination" aria-label="Phân trang">
      <span className="muted">
        Trang {page} / {pages} ({total} hồ sơ)
      </span>
      <button className="btn" disabled={page <= 1} onClick={() => onChange(Math.min(page - 1, pages))}>
        Trang trước
      </button>
      <button className="btn" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Trang sau
      </button>
    </nav>
  );
}
