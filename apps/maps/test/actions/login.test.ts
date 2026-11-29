import { beforeEach, describe, expect, it, vi } from "vitest";

const doraFetch = vi.fn();
vi.mock("@/lib/dora", () => ({
  doraFetch: (...args: unknown[]) => doraFetch(...args),
}));

vi.mock("next/headers", () => ({
  cookies: async () => ({ set: vi.fn() }),
}));

import { requestCodeAction, verifyCodeAction } from "@/app/login/actions";

describe("requestCodeAction", () => {
  beforeEach(() => {
    doraFetch.mockReset();
  });

  it("returns the success detail and echoes the email", async () => {
    doraFetch.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ detail: "If that email is registered, a login code has been sent." }),
        { status: 200 }
      )
    );

    const fd = new FormData();
    fd.set("email", "pm@example.com");
    const result = await requestCodeAction({ detail: null, error: null, email: null }, fd);

    expect(result.detail).toMatch(/login code/i);
    expect(result.error).toBeNull();
    expect(result.email).toBe("pm@example.com");
  });

  it("rejects an empty email", async () => {
    const fd = new FormData();
    fd.set("email", "");
    const result = await requestCodeAction({ detail: null, error: null, email: null }, fd);
    expect(result.error).toBe("Email is required");
    expect(doraFetch).not.toHaveBeenCalled();
  });

  it("returns dora's error body on failure", async () => {
    doraFetch.mockResolvedValueOnce(new Response("upstream went poof", { status: 502 }));
    const fd = new FormData();
    fd.set("email", "pm@example.com");
    const result = await requestCodeAction({ detail: null, error: null, email: null }, fd);
    expect(result.error).toContain("upstream went poof");
  });
});

describe("verifyCodeAction", () => {
  beforeEach(() => {
    doraFetch.mockReset();
  });

  // A JWT whose payload decodes to {"role":"pm"}. Header/signature are
  // throwaway — verifyCodeAction only inspects the payload.
  const PM_JWT = "x." + Buffer.from(JSON.stringify({ role: "pm" })).toString("base64url") + ".y";

  it("returns the role-specific home path on success", async () => {
    const headers = new Headers();
    headers.append("set-cookie", "dora_jwt=abc; Path=/; HttpOnly; Max-Age=3600; SameSite=Lax");
    doraFetch.mockResolvedValueOnce(
      new Response(JSON.stringify({ access_token: PM_JWT, token_type: "bearer" }), {
        status: 200,
        headers,
      })
    );

    const fd = new FormData();
    fd.set("email", "pm@example.com");
    fd.set("code", "123456");
    const result = await verifyCodeAction({ error: null, redirectTo: null }, fd);

    expect(result.error).toBeNull();
    expect(result.redirectTo).toBe("/dashboard");
  });

  it("surfaces dora's detail error", async () => {
    doraFetch.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Invalid or expired code" }), { status: 400 })
    );
    const fd = new FormData();
    fd.set("email", "pm@example.com");
    fd.set("code", "999999");
    const result = await verifyCodeAction({ error: null, redirectTo: null }, fd);
    expect(result.error).toBe("Invalid or expired code");
    expect(result.redirectTo).toBeNull();
  });

  it("rejects missing email or code", async () => {
    const fd = new FormData();
    fd.set("email", "");
    fd.set("code", "");
    const result = await verifyCodeAction({ error: null, redirectTo: null }, fd);
    expect(result.error).toBe("Email and code are required");
    expect(doraFetch).not.toHaveBeenCalled();
  });
});
