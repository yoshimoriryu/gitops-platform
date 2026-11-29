import { beforeEach, describe, expect, it, vi } from "vitest";

const create = vi.fn();
const del = vi.fn();
const submit = vi.fn();
const redirect = vi.fn((path: string) => {
  throw new Error(`NEXT_REDIRECT:${path}`);
});

vi.mock("@/lib/api", () => ({
  estimatesApi: {
    create: (...a: unknown[]) => create(...a),
    delete: (...a: unknown[]) => del(...a),
    submit: (...a: unknown[]) => submit(...a),
  },
}));
vi.mock("next/navigation", () => ({
  redirect: (path: string) => redirect(path),
}));
vi.mock("next/cache", () => ({
  revalidatePath: vi.fn(),
}));

import { createEstimateAction } from "@/app/estimates/new/actions";
import { deleteEstimateAction, submitEstimateAction } from "@/app/estimates/[id]/actions";

describe("estimates server actions", () => {
  beforeEach(() => {
    create.mockReset();
    del.mockReset();
    submit.mockReset();
    redirect.mockClear();
  });

  it("createEstimateAction returns the new id on success", async () => {
    create.mockResolvedValueOnce({ id: 99 });
    const result = await createEstimateAction({
      project_name: "P",
      client_name: "C",
      line_items: [],
      multiplier_ids: [],
    });
    expect(result).toEqual({ id: 99 });
  });

  it("createEstimateAction returns an error string on failure", async () => {
    create.mockRejectedValueOnce(new Error("validation failed"));
    const result = await createEstimateAction({
      project_name: "",
      client_name: "",
      line_items: [],
      multiplier_ids: [],
    });
    expect(result.error).toBe("validation failed");
  });

  it("deleteEstimateAction redirects to /dashboard after success", async () => {
    del.mockResolvedValueOnce(undefined);
    await expect(deleteEstimateAction(7)).rejects.toThrow("NEXT_REDIRECT:/dashboard");
    expect(del).toHaveBeenCalledWith(7);
  });

  it("submitEstimateAction redirects to /dashboard after success", async () => {
    submit.mockResolvedValueOnce({});
    await expect(submitEstimateAction(7, 12)).rejects.toThrow("NEXT_REDIRECT:/dashboard");
    expect(submit).toHaveBeenCalledWith(7, 12);
  });

  it("submitEstimateAction returns error and does not redirect on failure", async () => {
    submit.mockRejectedValueOnce(new Error("approver not found"));
    const result = await submitEstimateAction(7, 12);
    expect(result).toEqual({ error: "approver not found" });
    expect(redirect).not.toHaveBeenCalled();
  });
});
