import { money } from "../format";
import type { Claim } from "../types";

interface Props {
  items: Claim["line_items"];
  declaredTotal: number | null;
}

export function LineItems({ items, declaredTotal }: Props) {
  const sum = items.reduce((total, item) => total + item.amount_vnd, 0);
  const mismatch = declaredTotal !== null && declaredTotal !== sum;

  return (
    <div className="card flush">
      <table>
        <thead>
          <tr>
            <th>Khoản chi</th>
            <th className="number">Số tiền</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item, index) => (
            // Danh sách chỉ đọc, không sắp lại, nên dùng vị trí làm key được.
            <tr key={index}>
              <td>{item.description}</td>
              <td className="number">{money(item.amount_vnd)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr className={mismatch ? "mismatch" : undefined}>
            <th>Tổng các dòng</th>
            <th className="number">{money(sum)}</th>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
