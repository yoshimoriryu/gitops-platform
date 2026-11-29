import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const requestCodeAction = vi.fn();
const verifyCodeAction = vi.fn();
vi.mock("@/app/login/actions", () => ({
  requestCodeAction: (...args: unknown[]) => requestCodeAction(...args),
  verifyCodeAction: (...args: unknown[]) => verifyCodeAction(...args),
}));

const routerPush = vi.fn();
const routerRefresh = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: routerPush, refresh: routerRefresh }),
}));

import LoginForm from "@/app/login/LoginForm";

describe("LoginForm", () => {
  beforeEach(() => {
    requestCodeAction.mockReset();
    verifyCodeAction.mockReset();
    routerPush.mockReset();
    routerRefresh.mockReset();
  });

  it("requests a code, then verifies it and redirects on success", async () => {
    requestCodeAction.mockResolvedValueOnce({
      detail: "If that email is registered, a login code has been sent.",
      error: null,
      email: "pm@example.com",
    });
    verifyCodeAction.mockResolvedValueOnce({ error: null, redirectTo: "/dashboard" });

    render(<LoginForm />);

    // Phase 1: enter email
    await userEvent.type(screen.getByPlaceholderText(/yourcompany/i), "pm@example.com");
    await userEvent.click(screen.getByRole("button", { name: /send login code/i }));
    expect(requestCodeAction).toHaveBeenCalledOnce();

    // Phase 2: code prompt visible
    const codeField = await screen.findByPlaceholderText(/123456/);
    await userEvent.type(codeField, "424242");
    await userEvent.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(verifyCodeAction).toHaveBeenCalledOnce();
    expect(routerPush).toHaveBeenCalledWith("/dashboard");
  });

  it("shows an error message when request-code returns an error", async () => {
    requestCodeAction.mockResolvedValueOnce({ detail: null, error: "Boom", email: null });
    render(<LoginForm />);
    await userEvent.type(screen.getByPlaceholderText(/yourcompany/i), "pm@example.com");
    await userEvent.click(screen.getByRole("button", { name: /send login code/i }));

    expect(await screen.findByText("Boom")).toBeInTheDocument();
  });

  it("shows an error message when verify-code rejects the code", async () => {
    requestCodeAction.mockResolvedValueOnce({
      detail: "Code sent",
      error: null,
      email: "pm@example.com",
    });
    verifyCodeAction.mockResolvedValueOnce({
      error: "Invalid or expired code",
      redirectTo: null,
    });

    render(<LoginForm />);
    await userEvent.type(screen.getByPlaceholderText(/yourcompany/i), "pm@example.com");
    await userEvent.click(screen.getByRole("button", { name: /send login code/i }));

    const codeField = await screen.findByPlaceholderText(/123456/);
    await userEvent.type(codeField, "999999");
    await userEvent.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText(/invalid or expired code/i)).toBeInTheDocument();
    expect(routerPush).not.toHaveBeenCalled();
  });
});
