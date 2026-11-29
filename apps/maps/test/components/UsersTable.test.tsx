import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const addUserAction = vi.fn();
const deleteUserAction = vi.fn();
const updateRoleAction = vi.fn();
vi.mock("@/app/admin/users/actions", () => ({
  addUserAction: (...args: unknown[]) => addUserAction(...args),
  deleteUserAction: (...args: unknown[]) => deleteUserAction(...args),
  updateRoleAction: (...args: unknown[]) => updateRoleAction(...args),
}));

import UsersTable from "@/app/admin/users/UsersTable";
import type { User } from "@/lib/types";

const users: User[] = [
  {
    id: 1,
    email: "pm@example.com",
    name: "PM",
    role: "pm",
    created_at: "2026-01-01T00:00:00Z",
  },
];

describe("UsersTable", () => {
  beforeEach(() => {
    addUserAction.mockReset();
    deleteUserAction.mockReset();
    updateRoleAction.mockReset();
    vi.spyOn(window, "confirm").mockReturnValue(true);
  });

  it("calls addUserAction with form values", async () => {
    addUserAction.mockResolvedValueOnce({});
    render(<UsersTable users={users} />);
    await userEvent.type(screen.getByPlaceholderText("Email"), "new@example.com");
    await userEvent.type(screen.getByPlaceholderText("Full name"), "New User");
    await userEvent.click(screen.getByRole("button", { name: /add user/i }));

    expect(addUserAction).toHaveBeenCalledWith("new@example.com", "New User", "pm");
  });

  it("displays an error when addUserAction fails", async () => {
    addUserAction.mockResolvedValueOnce({ error: "Email already exists" });
    render(<UsersTable users={users} />);
    await userEvent.type(screen.getByPlaceholderText("Email"), "dup@example.com");
    await userEvent.type(screen.getByPlaceholderText("Full name"), "Dup");
    await userEvent.click(screen.getByRole("button", { name: /add user/i }));

    expect(await screen.findByText("Email already exists")).toBeInTheDocument();
  });

  it("calls deleteUserAction for the right user", async () => {
    deleteUserAction.mockResolvedValueOnce({});
    render(<UsersTable users={users} />);
    await userEvent.click(screen.getByRole("button", { name: /remove/i }));
    expect(deleteUserAction).toHaveBeenCalledWith(1);
  });
});
