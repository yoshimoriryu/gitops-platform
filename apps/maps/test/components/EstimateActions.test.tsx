import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const deleteEstimateAction = vi.fn();
const submitEstimateAction = vi.fn();
vi.mock("@/app/estimates/[id]/actions", () => ({
  deleteEstimateAction: (...args: unknown[]) => deleteEstimateAction(...args),
  submitEstimateAction: (...args: unknown[]) => submitEstimateAction(...args),
}));

import EstimateActions from "@/app/estimates/[id]/EstimateActions";
import type { User } from "@/lib/types";

const approvers: User[] = [
  {
    id: 7,
    email: "approver@example.com",
    name: "Approver Test",
    role: "approver",
    created_at: "2026-01-01T00:00:00Z",
  },
];

describe("EstimateActions", () => {
  beforeEach(() => {
    deleteEstimateAction.mockReset();
    submitEstimateAction.mockReset();
    vi.spyOn(window, "confirm").mockReturnValue(true);
  });

  it("calls deleteEstimateAction when delete is confirmed", async () => {
    deleteEstimateAction.mockResolvedValueOnce(undefined);
    render(<EstimateActions estimateId={123} approvers={approvers} />);
    await userEvent.click(screen.getByRole("button", { name: /delete/i }));
    expect(deleteEstimateAction).toHaveBeenCalledWith(123);
  });

  it("opens the submit modal and submits with the chosen approver", async () => {
    submitEstimateAction.mockResolvedValueOnce(undefined);
    render(<EstimateActions estimateId={123} approvers={approvers} />);
    await userEvent.click(screen.getByRole("button", { name: /submit for approval/i }));

    const select = screen.getByRole("combobox");
    await userEvent.selectOptions(select, "7");
    await userEvent.click(screen.getByRole("button", { name: /^submit$/i }));

    expect(submitEstimateAction).toHaveBeenCalledWith(123, 7);
  });
});
