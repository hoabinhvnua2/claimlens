import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type DragEvent, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { uploadClaim } from "../api";
import { messageOf } from "../format";

const ACCEPT = ["application/pdf", "image/jpeg", "image/png"];

export function UploadCard() {
  const [file, setFile] = useState<File | null>(null);
  const [policyId, setPolicyId] = useState("P-001");
  const [dragging, setDragging] = useState(false);
  const navigate = useNavigate();
  const client = useQueryClient();
  const upload = useMutation({
    mutationFn: () => uploadClaim(file!, policyId),
    onSuccess: (claim) => {
      client.invalidateQueries({ queryKey: ["claims"] });
      navigate(`/claims/${claim.id}`);
    },
  });

  function drop(event: DragEvent) {
    event.preventDefault(); // không chặn thì trình duyệt sẽ mở luôn file
    setDragging(false);
    setFile(event.dataTransfer.files[0] ?? null);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    upload.mutate();
  }

  return (
    <form className="card upload" onSubmit={submit}>
      <label
        className={dragging ? "dropzone over" : "dropzone"}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
      >
        <strong>{file ? file.name : "Kéo file vào đây hoặc bấm để chọn"}</strong>
        <span className="muted">PDF, JPEG hoặc PNG, tối đa 10 MB</span>
        <input
          type="file"
          className="visually-hidden"
          accept={ACCEPT.join(",")}
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </label>
      <label className="field">
        Hợp đồng
        <select value={policyId} onChange={(e) => setPolicyId(e.target.value)}>
          <option value="">Không có hợp đồng</option>
          <option value="P-001">P-001</option>
          <option value="P-002">P-002</option>
        </select>
      </label>
      {/* Khóa nút khi đang gửi: mỗi lần tải lên là một lần gọi Claude, tốn tiền. */}
      <button className="btn primary" type="submit" disabled={!file || upload.isPending}>
        {upload.isPending ? "Đang tải lên..." : "Tải hồ sơ lên"}
      </button>
      {upload.error && <p className="alert error">{messageOf(upload.error)}</p>}
    </form>
  );
}
