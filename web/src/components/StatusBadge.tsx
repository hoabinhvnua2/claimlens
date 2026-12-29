import { STATUS_LABELS } from "../format";
import type { Status } from "../types";

export const StatusBadge = ({ status }: { status: Status }) => (
  <span className={`badge ${status}`}>{STATUS_LABELS[status]}</span>
);
