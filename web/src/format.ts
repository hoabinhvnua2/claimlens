import type { Status } from "./types";

export const STATUS_LABELS: Record<Status, string> = {
  uploaded: "Đã tải lên",
  extracting: "Đang đọc",
  needs_review: "Chờ duyệt",
  approved: "Đã duyệt",
  rejected: "Từ chối",
  failed: "Đọc lỗi",
};

// AI đang xử lý: còn phải hỏi lại server.
export const isPending = (status: Status) => status === "uploaded" || status === "extracting";

export const money = (amount: number | null) =>
  amount === null ? "" : `${amount.toLocaleString("vi-VN")} đ`;

export const dateTime = (iso: string) => new Date(iso).toLocaleString("vi-VN");

export const messageOf = (error: unknown) =>
  error instanceof Error ? error.message : "Lỗi không rõ";
