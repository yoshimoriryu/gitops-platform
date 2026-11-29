import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { doraFetch } from "@/lib/dora";
import { getMetrics } from "@/lib/metrics";

describe("doraFetch", () => {
  const fetchMock = vi.fn();
  let out: string[];

  beforeEach(() => {
    out = [];
    process.env.LOG_LEVEL = "debug";
    vi.stubGlobal("fetch", fetchMock);
    vi.spyOn(process.stdout, "write").mockImplementation(((c: unknown) => {
      out.push(String(c));
      return true;
    }) as typeof process.stdout.write);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    fetchMock.mockReset();
  });

  it("records a metric per call with a templated route and returns the response", async () => {
    fetchMock.mockResolvedValueOnce(new Response("{}", { status: 200 }));
    const res = await doraFetch("/estimates/5", { method: "GET" });
    expect(res.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/estimates\/5$/),
      expect.objectContaining({ cache: "no-store" })
    );
    const text = await getMetrics().registry.metrics();
    expect(text).toMatch(/maps_upstream_requests_total\{[^}]*route="\/estimates\/:id"[^}]*status="200"/);
    expect(JSON.parse(out.at(-1)!)).toMatchObject({ level: "debug", msg: "dora request" });
  });

  it("logs 5xx as error and 4xx (non-401) as warn", async () => {
    fetchMock.mockResolvedValueOnce(new Response("x", { status: 503 }));
    await doraFetch("/users");
    fetchMock.mockResolvedValueOnce(new Response("x", { status: 403 }));
    await doraFetch("/users");
    fetchMock.mockResolvedValueOnce(new Response("x", { status: 401 }));
    await doraFetch("/auth/me");
    expect(out.map((l) => JSON.parse(l).level)).toEqual(["error", "warn", "debug"]);
  });

  it("counts network failures as status=error and rethrows", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("fetch failed"));
    await expect(doraFetch("/rate-catalog")).rejects.toThrow("fetch failed");
    const text = await getMetrics().registry.metrics();
    expect(text).toMatch(/maps_upstream_requests_total\{[^}]*route="\/rate-catalog"[^}]*status="error"/);
    expect(JSON.parse(out.at(-1)!)).toMatchObject({
      level: "error",
      msg: "dora request failed",
      err: { message: "fetch failed" },
    });
  });
});
