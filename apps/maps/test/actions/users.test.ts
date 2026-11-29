import { beforeEach, describe, expect, it, vi } from "vitest";

const create = vi.fn();
const del = vi.fn();
const update = vi.fn();
vi.mock("@/lib/api", () => ({
  usersApi: {
    create: (...a: unknown[]) => create(...a),
    delete: (...a: unknown[]) => del(...a),
    update: (...a: unknown[]) => update(...a),
  },
}));
vi.mock("next/cache", () => ({
  revalidatePath: vi.fn(),
}));

import { addUserAction, deleteUserAction, updateRoleAction } from "@/app/admin/users/actions";

describe("admin users server actions", () => {
  beforeEach(() => {
    create.mockReset();
    del.mockReset();
    update.mockReset();
  });

  it("addUserAction validates empty fields", async () => {
    const result = await addUserAction("", "", "pm");
    expect(result.error).toMatch(/required/i);
    expect(create).not.toHaveBeenCalled();
  });

  it("addUserAction succeeds with valid input", async () => {
    create.mockResolvedValueOnce({ id: 5 });
    const result = await addUserAction("a@b.com", "Alice", "pm");
    expect(result).toEqual({});
    expect(create).toHaveBeenCalledWith({ email: "a@b.com", name: "Alice", role: "pm" });
  });

  it("deleteUserAction surfaces api error", async () => {
    del.mockRejectedValueOnce(new Error("not found"));
    const result = await deleteUserAction(99);
    expect(result.error).toBe("not found");
  });

  it("updateRoleAction sends the new role", async () => {
    update.mockResolvedValueOnce({});
    await updateRoleAction(3, "admin");
    expect(update).toHaveBeenCalledWith(3, "admin");
  });
});
