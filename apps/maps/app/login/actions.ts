"use server";

import { cookies } from "next/headers";
import { doraFetch } from "@/lib/dora";
import { log } from "@/lib/log";

export interface RequestCodeState {
  detail: string | null;
  error: string | null;
  email: string | null;
}

export interface VerifyCodeState {
  error: string | null;
  redirectTo: string | null;
}

export async function requestCodeAction(
  _prev: RequestCodeState,
  formData: FormData
): Promise<RequestCodeState> {
  const email = String(formData.get("email") ?? "").trim();
  if (!email) return { detail: null, error: "Email is required", email: null };

  const res = await doraFetch("/auth/request-login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });

  if (!res.ok) {
    const body = await res.text();
    // No email in the log line: PII. Status + action is enough to alert on.
    log.warn("server action failed", { action: "requestCode", status: res.status });
    return { detail: null, error: body || `Failed (${res.status})`, email: null };
  }
  const data = (await res.json()) as { detail: string };
  return { detail: data.detail, error: null, email };
}

export async function verifyCodeAction(
  _prev: VerifyCodeState,
  formData: FormData
): Promise<VerifyCodeState> {
  const email = String(formData.get("email") ?? "").trim();
  const code = String(formData.get("code") ?? "").trim();
  if (!email || !code) return { error: "Email and code are required", redirectTo: null };

  const res = await doraFetch("/auth/verify-code", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, code }),
  });

  if (!res.ok) {
    const body = await res.text();
    let message = body || `Failed (${res.status})`;
    try {
      const parsed = JSON.parse(body);
      if (parsed?.detail) message = parsed.detail;
    } catch {
      // body wasn't JSON — keep the raw text
    }
    log.warn("server action failed", { action: "verifyCode", status: res.status });
    return { error: message, redirectTo: null };
  }

  // Forward dora's Set-Cookie header into Next's cookie jar so the
  // browser stores the JWT for subsequent requests.
  const jar = await cookies();
  for (const sc of res.headers.getSetCookie()) {
    const match = /^([^=]+)=([^;]+)/.exec(sc);
    if (!match) continue;
    const [, name, value] = match;
    const httpOnly = /HttpOnly/i.test(sc);
    const secure = /Secure/i.test(sc);
    const sameSite = /SameSite=(\w+)/i.exec(sc)?.[1]?.toLowerCase() as
      | "lax" | "strict" | "none" | undefined;
    const maxAge = Number(/Max-Age=(\d+)/i.exec(sc)?.[1] ?? "3600");
    jar.set({
      name,
      value,
      httpOnly,
      secure,
      sameSite,
      maxAge,
      path: "/",
    });
  }

  const data = (await res.json()) as { access_token: string };
  const [, payloadB64] = data.access_token.split(".");
  const payload = JSON.parse(
    Buffer.from(payloadB64.replace(/-/g, "+").replace(/_/g, "/"), "base64").toString("utf8")
  ) as { role: "admin" | "pm" | "approver" };

  const HOME: Record<typeof payload.role, string> = {
    pm: "/dashboard",
    approver: "/approvals",
    admin: "/admin/users",
  };
  return { error: null, redirectTo: HOME[payload.role] };
}
