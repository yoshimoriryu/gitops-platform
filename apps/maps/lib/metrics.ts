// Prometheus metrics for Mimir. Served by app/api/metrics/route.ts.
//
// Next.js may evaluate this module more than once (dev HMR, separate route
// bundles), and a Prometheus registry must be a process-wide singleton, so
// the instance is cached on globalThis.
//
// Scrape each pod directly (PodMonitor / pod annotations), not through the
// Service: every replica has its own registry.
import { Counter, Histogram, Registry, collectDefaultMetrics } from "@prometheus-io/client";

export interface Metrics {
  registry: Registry;
  /** Requests maps made to dora, by method / templated route / status ("error" = no response). */
  upstreamRequests: Counter<"method" | "route" | "status">;
  upstreamDuration: Histogram<"method" | "route" | "status">;
  /** Requests served by the /api/v1 pass-through proxy (iOS client). */
  proxyRequests: Counter<"method" | "route" | "status">;
  proxyDuration: Histogram<"method" | "route" | "status">;
}

const KEY = Symbol.for("procal.maps.metrics");
const LATENCY_BUCKETS = [0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10];

function create(): Metrics {
  const registry = new Registry();
  registry.setDefaultLabels({ service: process.env.OTEL_SERVICE_NAME ?? "maps" });
  // Node runtime: event loop lag, heap, GC, CPU, open handles.
  collectDefaultMetrics({ register: registry });

  const labelNames = ["method", "route", "status"] as const;
  return {
    registry,
    upstreamRequests: new Counter({
      name: "maps_upstream_requests_total",
      help: "Requests from maps to the dora API, by method, templated route and status.",
      labelNames,
      registers: [registry],
    }),
    upstreamDuration: new Histogram({
      name: "maps_upstream_request_duration_seconds",
      help: "Latency of requests from maps to the dora API.",
      labelNames,
      buckets: LATENCY_BUCKETS,
      registers: [registry],
    }),
    proxyRequests: new Counter({
      name: "maps_proxy_requests_total",
      help: "Requests handled by the /api/v1 pass-through proxy.",
      labelNames,
      registers: [registry],
    }),
    proxyDuration: new Histogram({
      name: "maps_proxy_request_duration_seconds",
      help: "End-to-end latency of the /api/v1 pass-through proxy.",
      labelNames,
      buckets: LATENCY_BUCKETS,
      registers: [registry],
    }),
  };
}

export function getMetrics(): Metrics {
  const g = globalThis as unknown as Record<symbol, Metrics | undefined>;
  return (g[KEY] ??= create());
}

/**
 * Collapse ids so label cardinality stays bounded:
 * `/estimates/42/submit?x=1` → `/estimates/:id/submit`.
 */
export function normalizeRoute(path: string): string {
  const clean = path.split("?")[0] || "/";
  return clean
    .split("/")
    .map((seg) => (/^\d+$/.test(seg) ? ":id" : seg))
    .join("/");
}
