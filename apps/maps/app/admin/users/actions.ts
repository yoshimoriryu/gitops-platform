"use server";

import { revalidatePath } from "next/cache";
import { usersApi } from "@/lib/api";
import type { Role } from "@/lib/types";
import { logActionError } from "@/lib/log";

export async function addUserAction(
  email: string,
  name: string,
  role: Role
): Promise<{ error?: string }> {
  if (!email.trim() || !name.trim()) {
    return { error: "Email and name are required." };
  }
  try {
    await usersApi.create({ email, name, role });
  } catch (e) {
    logActionError("addUser", e);
    return { error: e instanceof Error ? e.message : "Failed to create user" };
  }
  revalidatePath("/admin/users");
  return {};
}

export async function deleteUserAction(id: number): Promise<{ error?: string }> {
  try {
    await usersApi.delete(id);
  } catch (e) {
    logActionError("deleteUser", e);
    return { error: e instanceof Error ? e.message : "Failed to delete user" };
  }
  revalidatePath("/admin/users");
  return {};
}

export async function updateRoleAction(id: number, role: Role): Promise<{ error?: string }> {
  try {
    await usersApi.update(id, role);
  } catch (e) {
    logActionError("updateRole", e);
    return { error: e instanceof Error ? e.message : "Failed to update role" };
  }
  revalidatePath("/admin/users");
  return {};
}
