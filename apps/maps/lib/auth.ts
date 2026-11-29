import { redirect } from "next/navigation";
import { authApi, ApiError } from "./api";
import type { Role, User } from "./types";

const HOME: Record<Role, string> = {
  pm: "/dashboard",
  approver: "/approvals",
  admin: "/admin/users",
};

export function homePathFor(role: Role): string {
  return HOME[role];
}

export async function requireUser(allowedRoles?: Role[]): Promise<User> {
  let user: User;
  try {
    user = await authApi.me();
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) redirect("/login");
    throw e;
  }
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    redirect(HOME[user.role]);
  }
  return user;
}

export async function getOptionalUser(): Promise<User | null> {
  try {
    return await authApi.me();
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return null;
    throw e;
  }
}
