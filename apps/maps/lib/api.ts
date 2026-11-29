import "server-only";
import { cookies } from "next/headers";
import {
  COOKIE_NAME,
  type Approval,
  type AuditLog,
  type CreateEstimatePayload,
  type Estimate,
  type Multiplier,
  type RateCatalog,
  type Role,
  type User,
} from "./types";
import { doraFetch } from "./dora";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function serverFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const jar = await cookies();
  const token = jar.get(COOKIE_NAME)?.value;
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await doraFetch(path, { ...init, headers });
  if (!res.ok) {
    const body = await res.text();
    let message = body || res.statusText;
    if (body) {
      try {
        const parsed = JSON.parse(body);
        if (parsed && typeof parsed.detail === "string") message = parsed.detail;
      } catch {
        // body wasn't JSON — fall through with the raw text
      }
    }
    throw new ApiError(res.status, message);
  }
  const text = await res.text();
  return text ? (JSON.parse(text) as T) : (undefined as T);
}

export const authApi = {
  me: () => serverFetch<User>("/auth/me"),
};

export const estimatesApi = {
  list: () => serverFetch<Estimate[]>("/estimates"),
  get: (id: number) => serverFetch<Estimate>(`/estimates/${id}`),
  create: (p: CreateEstimatePayload) =>
    serverFetch<Estimate>("/estimates", { method: "POST", body: JSON.stringify(p) }),
  delete: (id: number) =>
    serverFetch<void>(`/estimates/${id}`, { method: "DELETE" }),
  submit: (id: number, approver_id: number) =>
    serverFetch<Approval>(`/estimates/${id}/submit`, {
      method: "POST",
      body: JSON.stringify({ approver_id }),
    }),
};

export const approvalsApi = {
  list: () => serverFetch<Approval[]>("/approvals"),
  get: (id: number) => serverFetch<Approval>(`/approvals/${id}`),
  getEstimate: (id: number) => serverFetch<Estimate>(`/approvals/${id}/estimate`),
  auditLog: (id: number) => serverFetch<AuditLog[]>(`/approvals/${id}/audit`),
  decide: (id: number, decision: "approved" | "rejected", comment?: string) =>
    serverFetch<Approval>(`/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, comment }),
    }),
};

export const rateCatalogApi = {
  list: () => serverFetch<RateCatalog[]>("/rate-catalog"),
};

export const multipliersApi = {
  list: () => serverFetch<Multiplier[]>("/multipliers"),
};

export const usersApi = {
  list: () => serverFetch<User[]>("/users"),
  listApprovers: () => serverFetch<User[]>("/users/approvers"),
  create: (p: { email: string; name: string; role: Role }) =>
    serverFetch<User>("/users", { method: "POST", body: JSON.stringify(p) }),
  update: (id: number, role: Role) =>
    serverFetch<User>(`/users/${id}`, { method: "PATCH", body: JSON.stringify({ role }) }),
  delete: (id: number) =>
    serverFetch<void>(`/users/${id}`, { method: "DELETE" }),
};
