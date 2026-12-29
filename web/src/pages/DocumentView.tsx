// KHÁI NIỆM: object URL
// - Là gì: URL.createObjectURL(blob) cho một địa chỉ "blob:..." trỏ tới dữ liệu trong bộ nhớ tab.
// - Vì sao ở đây: <iframe> và <img> không gửi được header x-api-key, nên phải fetch bằng code
//   rồi đưa địa chỉ tạm cho thẻ hiển thị.
// - Yếu: phải tải hết file trước, và phải revokeObjectURL, không thì bộ nhớ không được giải phóng.
import { useEffect, useState } from "react";
import { messageOf } from "../format";
import { useClaimFile } from "../queries";

export function DocumentView({ claimId }: { claimId: number }) {
  const { data: blob, error } = useClaimFile(claimId);
  const [url, setUrl] = useState("");

  useEffect(() => {
    if (!blob) return;
    const created = URL.createObjectURL(blob);
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [blob]);

  if (error) return <p className="alert error">{messageOf(error)}</p>;
  if (!blob || !url) return <p className="empty muted">Đang tải giấy tờ...</p>;
  return blob.type.startsWith("image/") ? (
    <img src={url} alt="Giấy tờ của hồ sơ" />
  ) : (
    // #navpanes=0: ẩn cột ảnh thu nhỏ của trình xem PDF; view=FitH: vừa chiều ngang khung.
    <iframe src={`${url}#navpanes=0&view=FitH`} title="Giấy tờ của hồ sơ" />
  );
}
