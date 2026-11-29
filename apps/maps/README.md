# maps — Procal web UI

`maps` is the Next.js 16 (App Router, TypeScript) front end for **Procal** (Project Cost
Calculator). It renders on the server and talks to the `dora` FastAPI backend over the cluster
network; the browser never calls dora directly. It also exposes a pass-through proxy at
`/api/v1/*` so the iOS client can reach dora through the public load balancer.

```
browser ──▶ maps (SSR, server actions) ──▶ dora ──▶ Postgres / SQS
iOS     ──▶ maps /api/v1/* ─proxy──────▶ dora
```

Roles land on different homes: `pm` → `/dashboard`, `approver` → `/approvals`,
`admin` → `/admin/users`. Auth is an email login code issued by dora; the JWT is kept in an
HttpOnly cookie.

## Run

```bash
pnpm install
DORA_INTERNAL_URL=http://localhost:8000 pnpm dev      # http://localhost:3000
pnpm exec tsc --noEmit && pnpm test                   # what CI runs
docker compose up --build                             # container against a dora on the host
```

| Env | Purpose |
|---|---|
| `DORA_INTERNAL_URL` | Base URL of dora (default `http://localhost:8000`). |
| `LOG_LEVEL` | `debug` \| `info` \| `warn` \| `error` (default `info`). |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | OTLP/HTTP receiver (e.g. `http://alloy.observability:4318`). Unset → tracing off. |
| `OTEL_SERVICE_NAME` | Service name in traces/logs/metrics (default `maps`). |

## Observability

maps is wired for the Grafana LGTM stack (Loki, Grafana, Tempo, Mimir). It emits standard
signals; a collector (Grafana Alloy / OTel Collector / Prometheus) ships them.

| Signal | How | Where |
|---|---|---|
| **Logs** → Loki | JSON lines on stdout: `ts`, `level`, `service`, `msg`, structured fields, and `trace_id`/`span_id` when a span is active. Emitted for every dora call (`lib/dora.ts`), every proxied request, and every server action that fails — previously those errors were swallowed into the UI string. No email addresses or codes are logged. | `lib/log.ts` |
| **Metrics** → Mimir/Prometheus | `GET /api/metrics`: Node runtime defaults (event-loop lag, heap, GC, CPU) plus `maps_upstream_requests_total` / `maps_upstream_request_duration_seconds{method,route,status}` for calls to dora and `maps_proxy_requests_total` / `maps_proxy_request_duration_seconds` for `/api/v1`. Ids are templated (`/estimates/:id`). Each replica has its own registry: scrape pods, not the Service. | `lib/metrics.ts`, `app/api/metrics/route.ts` |
| **Traces** → Tempo | `@vercel/otel` via the Next.js `instrumentation.ts` hook: spans for route handlers, server actions, rendering and every outbound `fetch`, with W3C `traceparent` propagated to dora so one trace covers maps → dora → SQS → boots. OTLP/HTTP (protobuf). **Off unless an endpoint is set.** | `instrumentation.ts` |
| **Health** | `GET /api/health` → `200 {"status":"ok"}`, dependency-free. Point probes here rather than at `/`, which calls dora on every hit. | `app/api/health/route.ts` |

Quick check:

```bash
curl -s localhost:3000/api/health
curl -s localhost:3000/api/metrics | grep ^maps_
```
