import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const decideAction = vi.fn();
vi.mock("@/app/approvals/[id]/actions", () => ({
  decideAction: (...args: unknown[]) => decideAction(...args),
}));

import DecisionForm from "@/app/approvals/[id]/DecisionForm";

describe("DecisionForm", () => {
  beforeEach(() => {
    decideAction.mockReset();
  });

  it("approves with no comment", async () => {
    decideAction.mockResolvedValueOnce({});
    render(<DecisionForm approvalId={42} />);
    await userEvent.click(screen.getByRole("button", { name: /approve/i }));
    await userEvent.click(screen.getByRole("button", { name: /confirm/i }));

    expect(decideAction).toHaveBeenCalledWith(42, "approved", "");
  });

  it("requires a comment when rejecting (server-side enforced) and forwards it", async () => {
    decideAction.mockResolvedValueOnce({});
    render(<DecisionForm approvalId={42} />);
    await userEvent.click(screen.getByRole("button", { name: /reject/i }));
    const textarea = screen.getByPlaceholderText(/comment/i);
    await userEvent.type(textarea, "Too expensive");
    await userEvent.click(screen.getByRole("button", { name: /confirm/i }));

    expect(decideAction).toHaveBeenCalledWith(42, "rejected", "Too expensive");
  });

  it("displays the error returned by the action", async () => {
    decideAction.mockResolvedValueOnce({ error: "Permission denied" });
    render(<DecisionForm approvalId={42} />);
    await userEvent.click(screen.getByRole("button", { name: /approve/i }));
    await userEvent.click(screen.getByRole("button", { name: /confirm/i }));

    expect(await screen.findByText("Permission denied")).toBeInTheDocument();
  });
});
