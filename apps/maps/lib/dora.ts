// Server-only helpers for talking to dora. Every call to the backend — the
// cookie-bound serverFetch in lib/api.ts, the login actions and the /api/v1
// proxy — goes through doraFetch, so this is the one place that records
// upstream metrics and logs. The OTel fetch instrumentation (instrumentation.ts)
// adds the client span and traceparent header on top.

import { getMetrics, normalizeRoute } from "./metrics";
import { log, serializeError } from "./log";

export const DORA_INTERNAL_URL = process.env.DORA_INTERNAL_URL ?? "http://localhost:8000";

export async function doraFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const method = (init.method ?? "GET").toUpperCase();
  const route = normalizeRoute(path);
  const metrics = getMetrics();
  const start = performance.now();

  let res: Response;
  try {
    res = await fetch(`${DORA_INTERNAL_URL}${path}`, { ...init, cache: "no-store" });
  } catch (err) {
    const duration_ms = round(performance.now() - start);
    metrics.upstreamRequests.inc({ method, route, status: "error" });
    metrics.upstreamDuration.observe({ method, route, status: "error" }, duration_ms / 1000);
    log.error("dora request failed", {
      upstream: { method, route, duration_ms },
      err: serializeError(err),
    });
    throw err;
  }

  const duration_ms = round(performance.now() - start);
  const status = String(res.status);
  metrics.upstreamRequests.inc({ method, route, status });
  metrics.upstreamDuration.observe({ method, route, status }, duration_ms / 1000);

  const fields = { upstream: { method, route, status: res.status, duration_ms } };
  if (res.status >= 500) log.error("dora responded with a server error", fields);
  else if (res.status >= 400 && res.status !== 401) log.warn("dora rejected request", fields);
  else log.debug("dora request", fields);

  return res;
}

function round(ms: number): number {
  return Math.round(ms * 100) / 100;
}
