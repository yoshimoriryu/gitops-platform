import { beforeEach, describe, expect, it, vi } from "vitest";

const decide = vi.fn();
vi.mock("@/lib/api", () => ({
  approvalsApi: {
    decide: (...a: unknown[]) => decide(...a),
  },
}));
vi.mock("next/cache", () => ({
  revalidatePath: vi.fn(),
}));

import { decideAction } from "@/app/approvals/[id]/actions";

describe("decideAction", () => {
  beforeEach(() => {
    decide.mockReset();
  });

  it("forwards approved decision", async () => {
    decide.mockResolvedValueOnce({});
    const result = await decideAction(42, "approved", "");
    expect(result).toEqual({});
    expect(decide).toHaveBeenCalledWith(42, "approved", undefined);
  });

  it("rejects a rejection without comment", async () => {
    const result = await decideAction(42, "rejected", "   ");
    expect(result.error).toMatch(/comment is required/i);
    expect(decide).not.toHaveBeenCalled();
  });

  it("forwards a rejection with comment", async () => {
    decide.mockResolvedValueOnce({});
    const result = await decideAction(42, "rejected", "too high");
    expect(result).toEqual({});
    expect(decide).toHaveBeenCalledWith(42, "rejected", "too high");
  });

  it("returns api error message", async () => {
    decide.mockRejectedValueOnce(new Error("already decided"));
    const result = await decideAction(42, "approved", "");
    expect(result.error).toBe("already decided");
  });
});
