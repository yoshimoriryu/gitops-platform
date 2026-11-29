import { describe, expect, it } from "vitest";
import { getMetrics, normalizeRoute } from "@/lib/metrics";

describe("normalizeRoute", () => {
  it("collapses numeric ids and drops the query string", () => {
    expect(normalizeRoute("/estimates/42/submit?x=1")).toBe("/estimates/:id/submit");
    expect(normalizeRoute("/users")).toBe("/users");
    expect(normalizeRoute("/approvals/7")).toBe("/approvals/:id");
    expect(normalizeRoute("")).toBe("/");
  });
});

describe("getMetrics", () => {
  it("is a process-wide singleton", () => {
    expect(getMetrics()).toBe(getMetrics());
  });

  it("exposes app and Node default metrics in Prometheus text format", async () => {
    const m = getMetrics();
    m.upstreamRequests.inc({ method: "GET", route: "/estimates/:id", status: "200" });
    const text = await m.registry.metrics();
    expect(text).toContain("maps_upstream_requests_total");
    expect(text).toContain('route="/estimates/:id"');
    expect(text).toContain('service="maps"');
    expect(text).toContain("process_cpu_seconds_total");
    expect(text).toContain("nodejs_eventloop_lag_seconds");
    expect(m.registry.contentType).toContain("text/plain");
  });
});
