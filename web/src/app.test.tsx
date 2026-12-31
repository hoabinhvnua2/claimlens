// @vitest-environment jsdom
//
// KHÁI NIỆM: test component với Testing Library
// - Là gì: dựng component trong DOM giả (jsdom), rồi thao tác như người dùng: tìm theo nhãn, bấm,
//   gõ. fetch được thay bằng bản giả nên không cần server.
// - Mạnh: test hành vi, đổi cách viết component mà test không hỏng. Yếu: jsdom không vẽ giao diện
//   thật, nên lỗi CSS, trình xem PDF, kéo thả... không bắt được.
// - Vì sao dựng cả app chứ không từng component: điều cần kiểm tra là luồng (router, cache, form).
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { setKey } from "./auth";
import { queryClient } from "./queries";
import { routes } from "./routes";
import type { Claim } from "./types";

const claim: Claim = {
  id: 1,
  policy_id: "P-001",
  status: "needs_review",
  hospital: "Bệnh viện A",
  total_vnd: 500_000,
  warnings: [],
  created_at: "2026-12-29T00:00:00Z",
  admission_date: null,
  discharge_date: null,
  diagnosis: "Cúm",
  patient_name: "N*** V*** A***",
  line_items: [],
  decision: null,
  proposal: null,
  version: 1,
};

/** Các request app đã gửi, ví dụ "PATCH /api/claims/1". */
let sent: { call: string; body: unknown }[] = [];
let status = 200;
/** Hồ sơ đang nằm trên server giả; test đổi nó để giả làm người duyệt khác. */
let stored = claim;
let decisionStatus = 200;

beforeEach(() => {
  sent = [];
  status = 200;
  stored = claim;
  decisionStatus = 200;
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const body = typeof init.body === "string" ? JSON.parse(init.body) : undefined;
    sent.push({ call: `${init.method ?? "GET"} ${url}`, body });
    if (status !== 200) return Response.json({ detail: "lỗi" }, { status });
    if (url.endsWith("/decision") && decisionStatus !== 200) {
      return Response.json({ detail: "lỗi" }, { status: decisionStatus });
    }
    // Giống server thật: version gửi lên khác bản đang lưu thì từ chối.
    if (body && body.version !== stored.version) {
      return Response.json({ detail: "Hồ sơ vừa thay đổi" }, { status: 409 });
    }
    if (url.endsWith("/file")) return new Response("%PDF", { headers: {} });
    if (url.startsWith("/api/claims?")) {
      return Response.json({ items: [claim], total: 45, counts: { needs_review: 45 } });
    }
    return Response.json({ ...stored, ...(body as object) });
  });
  // jsdom không có hai hàm này.
  URL.createObjectURL = () => "blob:test";
  URL.revokeObjectURL = () => {};
  setKey("test-key");
});

afterEach(() => {
  cleanup();
  queryClient.clear();
  vi.unstubAllGlobals();
});

function open(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { router, user: userEvent.setup() };
}

const button = (name: string) => screen.getByRole<HTMLButtonElement>("button", { name });

// Nút "Xác nhận" bỏ qua cú nhấp đến quá sớm, nên test phải chờ như người thật.
const afterDoubleClickTime = () => new Promise((resolve) => setTimeout(resolve, 550));

it("blocks approval while edited, then saves only the changed field", async () => {
  const { user } = open("/claims/1");
  const diagnosis = await screen.findByLabelText("Chẩn đoán");
  expect(button("Duyệt").disabled).toBe(false);

  await user.clear(diagnosis);
  await user.type(diagnosis, "Viêm phổi");
  expect(button("Duyệt").disabled).toBe(true);
  await user.click(button("Lưu thay đổi"));

  await vi.waitFor(() => expect(button("Duyệt").disabled).toBe(false));
  const patch = sent.find((r) => r.call === "PATCH /api/claims/1");
  expect(patch?.body).toEqual({ version: 1, diagnosis: "Viêm phổi" });
});

it("refuses to save an amount it cannot read", async () => {
  const { user } = open("/claims/1");
  const total = await screen.findByLabelText(/Tổng chi phí/);

  await user.clear(total);
  await user.type(total, "-5000");

  await screen.findByText(/Số tiền không hợp lệ/);
  expect(button("Lưu thay đổi").disabled).toBe(true);
  expect(button("Duyệt").disabled).toBe(true);
});

it("sends a decision only after it is confirmed", async () => {
  const { user } = open("/claims/1");
  await user.click(await screen.findByRole("button", { name: "Từ chối" }));
  expect(sent.some((r) => r.call.startsWith("POST"))).toBe(false);

  await afterDoubleClickTime();
  await user.click(button("Xác nhận"));

  await vi.waitFor(() =>
    expect(sent.find((r) => r.call === "POST /api/claims/1/decision")?.body).toEqual({
      version: 1,
      decision: "rejected",
      note: null,
    }),
  );
});

it.each(["Duyệt", "Từ chối"])("does not decide on a double click on %s", async (name) => {
  const { user } = open("/claims/1");
  await user.click(await screen.findByRole("button", { name }));
  await user.click(button("Xác nhận")); // cú nhấp thứ hai, đến ngay sau đó

  expect(sent.some((r) => r.call.startsWith("POST"))).toBe(false);
  expect(button("Xác nhận").disabled).toBe(false); // vẫn chờ xác nhận thật
});

it("does not treat another reviewer's correction as an edit", async () => {
  queryClient.setQueryData(["claim", 1], claim); // bản cũ còn trong cache
  stored = { ...claim, total_vnd: 600_000 };
  open("/claims/1");

  const total = await screen.findByLabelText<HTMLInputElement>(/Tổng chi phí/);
  expect(total.value).toBe("500000");
  await vi.waitFor(() => expect(total.value).toBe("600000"));
  expect(button("Duyệt").disabled).toBe(false);
});

it("keeps the typed text after a stale save, then saves on the new version", async () => {
  const { user } = open("/claims/1");
  const diagnosis = await screen.findByLabelText<HTMLInputElement>("Chẩn đoán");
  const total = screen.getByLabelText<HTMLInputElement>(/Tổng chi phí/);
  await user.type(diagnosis, " A");
  stored = { ...claim, diagnosis: "Cúm B", total_vnd: 600_000, version: 2 };

  await user.click(button("Lưu thay đổi"));

  await screen.findByText("Hồ sơ vừa thay đổi");
  await screen.findByText(/Người khác vừa sửa cùng ô/);
  expect(total.value).toBe("600000"); // ô không sửa thì theo bản mới
  expect(diagnosis.value).toBe("Cúm A"); // ô đang sửa thì giữ nguyên

  await user.click(button("Lưu thay đổi"));
  await vi.waitFor(() =>
    expect(sent.findLast((r) => r.call.startsWith("PATCH"))?.body).toEqual({
      version: 2,
      diagnosis: "Cúm A",
    }),
  );
});

it("asks for the decision again when the claim changed meanwhile", async () => {
  const { user } = open("/claims/1");
  await user.click(await screen.findByRole("button", { name: "Duyệt" }));
  stored = { ...claim, total_vnd: 600_000, version: 2 };
  await afterDoubleClickTime();

  await user.click(button("Xác nhận"));

  await screen.findByText("Hồ sơ vừa thay đổi");
  expect(screen.queryByRole("button", { name: "Xác nhận" })).toBeNull();
  const total = screen.getByLabelText<HTMLInputElement>(/Tổng chi phí/);
  await vi.waitFor(() => expect(total.value).toBe("600000"));
});

it("shows the other reviewer's decision after a 409", async () => {
  const { user } = open("/claims/1");
  await user.click(await screen.findByRole("button", { name: "Từ chối" }));
  decisionStatus = 409;
  stored = {
    ...claim,
    status: "approved",
    decision: { actor: "binh", at: "2026-12-29T01:00:00Z", note: null },
  };

  await afterDoubleClickTime();
  await user.click(button("Xác nhận"));

  await screen.findByText(/Đã duyệt bởi binh/);
  expect(screen.queryByRole("button", { name: "Từ chối" })).toBeNull();
  expect(screen.getByRole("alert").textContent).toMatch(/không được ghi nhận/);
});

it("says a save was not recorded when the claim was decided meanwhile", async () => {
  const { user } = open("/claims/1");
  await user.type(await screen.findByLabelText("Chẩn đoán"), " nặng");
  stored = {
    ...claim,
    status: "approved",
    version: 2,
    decision: { actor: "binh", at: "2026-12-30T01:00:00Z", note: null },
  };

  await user.click(button("Lưu thay đổi"));

  await screen.findByText(/Đã duyệt bởi binh/);
  expect(screen.getByRole("alert").textContent).toMatch(/không được ghi nhận/);
});

it("asks before leaving with unsaved changes", async () => {
  const { user, router } = open("/claims/1");
  await user.type(await screen.findByLabelText("Chẩn đoán"), " nặng");
  const back = screen.getByRole("link", { name: "← Danh sách hồ sơ" });

  await user.click(back);
  await user.click(await screen.findByRole("button", { name: "Ở lại" }));
  expect(router.state.location.pathname).toBe("/claims/1");

  await user.click(back);
  await user.click(await screen.findByRole("button", { name: "Bỏ thay đổi" }));
  await vi.waitFor(() => expect(router.state.location.pathname).toBe("/"));
});

const proposal: Claim["proposal"] = {
  recommendation: "approve",
  reason: "Không có khoản loại trừ",
  payout_vnd: 7_880_000,
  excluded: [],
  clauses: [],
  note_claim_ids: [],
  steps: [{ tool: "calculate_payout", ok: true }],
  at: "2026-12-30T01:00:00Z",
  outdated: false,
};

it("asks the AI for a proposal and shows it without deciding", async () => {
  const { user } = open("/claims/1");
  const run = await screen.findByRole("button", { name: "Đánh giá bằng AI" });
  stored = { ...claim, proposal };

  await user.click(run);

  await screen.findByText("Đề xuất duyệt");
  screen.getByText("7.880.000 đ");
  expect(sent.filter((r) => r.call.startsWith("POST")).map((r) => r.call)).toEqual([
    "POST /api/claims/1/assess",
  ]);
});

it("shows which clause each excluded line comes from", async () => {
  stored = {
    ...claim,
    proposal: {
      ...proposal,
      excluded: [{ description: "Suất ăn", amount_vnd: 90_000, articles: [13] }],
      clauses: [
        { article: 6, title: "Quyền lợi phẫu thuật" },
        { article: 13, title: "Loại trừ suất ăn" },
      ],
    },
  };
  open("/claims/1");

  await screen.findByText("Điều 13. Loại trừ suất ăn");
  screen.getByText("Căn cứ khác:");
  screen.getByText("Điều 6. Quyền lợi phẫu thuật");
});

it("links to the claims whose notes the AI relied on", async () => {
  stored = { ...claim, proposal: { ...proposal, note_claim_ids: [7] } };
  open("/claims/1");

  const link = await screen.findByRole("link", { name: "#7" });

  expect(link.getAttribute("href")).toBe("/claims/7");
});

it("warns that the proposal is outdated and waits for unsaved edits", async () => {
  stored = { ...claim, proposal: { ...proposal, outdated: true } };
  const { user } = open("/claims/1");
  await screen.findByText(/có thể không còn đúng/);

  await user.type(screen.getByLabelText("Chẩn đoán"), " nặng");

  expect(button("Đánh giá lại").disabled).toBe(true);
});

it("asks the server for the next page and keeps it in the URL", async () => {
  const { user, router } = open("/?status=needs_review");
  await screen.findByText("Trang 1 / 3 (45 hồ sơ)");

  await user.click(button("Trang sau"));

  await screen.findByText("Trang 2 / 3 (45 hồ sơ)");
  expect(router.state.location.search).toBe("?status=needs_review&page=2");
  expect(sent.at(-1)?.call).toBe("GET /api/claims?page=2&page_size=20&status=needs_review");
});

it("returns to sign-in when the key is refused", async () => {
  status = 401;
  open("/");

  await screen.findByRole("heading", { name: "Đăng nhập người duyệt" });
});
