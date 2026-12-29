// KHÁI NIỆM: object URL
// - Là gì: URL.createObjectURL(blob) cho một địa chỉ "blob:..." trỏ tới dữ liệu trong bộ nhớ tab.
// - Vì sao ở đây: <iframe> và <img> không gửi được header x-api-key, nên phải fetch bằng code
//   rồi đưa địa chỉ tạm cho thẻ hiển thị.
// - Yếu: phải tải hết file trước, và phải revokeObjectURL, không thì bộ nhớ không được giải phóng.
import { useEffect, useState } from "react";
import { getFile } from "./api";
import { messageOf } from "./format";

export function DocumentView({ claimId }: { claimId: number }) {
  const [file, setFile] = useState<{ url: string; type: string } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let url = "";
    let cancelled = false;
    getFile(claimId).then(
      (blob) => {
        if (cancelled) return;
        url = URL.createObjectURL(blob);
        setFile({ url, type: blob.type });
      },
      (reason) => setError(messageOf(reason)),
    );
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [claimId]);

  if (error) return <p className="error">{error}</p>;
  if (!file) return <p>Đang tải giấy tờ...</p>;
  return file.type.startsWith("image/") ? (
    <img src={file.url} alt="Giấy tờ của hồ sơ" />
  ) : (
    <iframe src={file.url} title="Giấy tờ của hồ sơ" />
  );
}
