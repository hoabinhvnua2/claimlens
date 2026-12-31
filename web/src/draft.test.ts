import { describe, expect, it } from "vitest";
import { errorMessage } from "./api";
import { changedFields, hasInvalidTotal, parseMoney, rebaseDraft, toDraft } from "./draft";
import type { Claim } from "./types";

const claim: Claim = {
  id: 1,
  policy_id: "P-001",
  status: "needs_review",
  hospital: "Bệnh viện A",
  total_vnd: 6_800_000,
  warnings: [],
  created_at: "2026-12-29T00:00:00Z",
  admission_date: "2026-03-01",
  discharge_date: null,
  diagnosis: "Cúm",
  patient_name: "N*** V*** A***",
  line_items: [],
  decision: null,
  proposal: null,
  version: 1,
};

describe("changedFields", () => {
  it("sends nothing when nothing changed, not even the masked name", () => {
    expect(changedFields(claim, toDraft(claim))).toEqual({});
  });

  it("sends only the edited fields, and null for a cleared one", () => {
    const draft = { ...toDraft(claim), total_vnd: "6.080.000", diagnosis: " " };

    expect(changedFields(claim, draft)).toEqual({ total_vnd: 6_080_000, diagnosis: null });
  });

  it("ignores stray spaces and empty strings the AI stored", () => {
    const messy = { ...claim, hospital: "Bệnh viện A ", diagnosis: "" };

    expect(changedFields(messy, toDraft(messy))).toEqual({});
  });

  it("never sends an unreadable total, but reports it", () => {
    const draft = { ...toDraft(claim), total_vnd: "-5000" };

    expect(changedFields(claim, draft)).toEqual({});
    expect(hasInvalidTotal(claim, draft)).toBe(true);
    expect(hasInvalidTotal(claim, toDraft(claim))).toBe(false);
  });
});

describe("rebaseDraft", () => {
  const latest = { ...claim, total_vnd: 6_080_000 };

  it("takes the new value where the reviewer edited nothing, and keeps their edits", () => {
    const draft = { ...toDraft(claim), diagnosis: "Viêm phổi" };

    const result = rebaseDraft(claim, latest, draft);

    expect(result.conflict).toBe(false);
    expect(changedFields(latest, result.draft)).toEqual({ diagnosis: "Viêm phổi" });
  });

  it("reports a conflict only when both changed a field to different values", () => {
    const other = { ...toDraft(claim), total_vnd: "7.000.000" };
    const same = { ...toDraft(claim), total_vnd: "6.080.000" };

    expect(rebaseDraft(claim, latest, other).conflict).toBe(true);
    expect(rebaseDraft(claim, latest, other).draft.total_vnd).toBe("7.000.000");
    expect(rebaseDraft(claim, latest, same).conflict).toBe(false);
  });
});

it("reads money written with separators", () => {
  expect(parseMoney("6,080,000 đ")).toBe(6_080_000);
  expect(parseMoney("6 080 000")).toBe(6_080_000);
  expect(parseMoney("6080000")).toBe(6_080_000);
  expect(parseMoney("")).toBeNull();
});

it("drops zero decimals instead of multiplying by 100", () => {
  expect(parseMoney("6.080.000,00")).toBe(6_080_000);
  expect(parseMoney("6,080,000.00 VND")).toBe(6_080_000);
});

it.each(["-5000", "6.080.000,50", "6.08", "6.080,000", "1.2.3", "sáu triệu", "đ"])(
  "refuses to guess %s",
  (text) => {
    expect(parseMoney(text)).toBe("invalid");
  },
);

it("turns FastAPI errors into one line", () => {
  const body = { detail: [{ loc: ["body", "total_vnd"], msg: "must be >= 0" }] };

  expect(errorMessage(body, 422)).toBe("total_vnd: must be >= 0");
  expect(errorMessage(null, 500)).toBe("Lỗi 500");
});
