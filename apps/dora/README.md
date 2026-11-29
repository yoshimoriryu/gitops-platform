# dora — Procal API

`dora` is the FastAPI backend for **Procal** (Project Cost Calculator): email-OTP auth, users
and roles (`admin` / `pm` / `approver`), rate catalog, estimates and the approval workflow.
It talks to Postgres (RDS in prod, TLS enforced) and publishes notification events to SQS,
which the `boots` worker turns into emails. `maps` (Next.js) is the web front end.

```
maps ──HTTP──▶ dora ──SQL──▶ Postgres
                 └──publish──▶ SQS ──▶ boots ──SMTP──▶ inbox
```

## Run locally

```bash
docker compose up --build        # postgres + elasticmq (SQS stand-in) + migrate + seed + api
curl -s localhost:8000/health
```

Config is env-driven (`app/config.py`). With `DATABASE_URL` + `JWT_SECRET` set (compose) no AWS
access is needed; otherwise secrets are read from Secrets Manager (`SECRET_NAME`).

## Tests

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest
```

Tests run with `APP_ENV=test` (in-memory SQLite, mocked SQS, tracing off).

## Observability

dora is wired for the Grafana LGTM stack (Loki, Grafana, Tempo, Mimir). It emits standard
signals only; a collector (Grafana Alloy / OTel Collector / Prometheus) ships them.
Implementation: `app/observability.py`.

| Signal | How | Configure |
|---|---|---|
| **Logs** → Loki | JSON lines on stdout. Every line has `ts`, `level`, `service`, `logger`, `msg`, plus `request_id` and `trace_id`/`span_id` when present. One structured access line per request (`http.method`, `http.route`, `http.status`, `http.duration_ms`) replaces uvicorn's text access log. Probe/scrape paths are silent. | `LOG_LEVEL` (default `INFO`), `LOG_FORMAT` = `json`\|`text` (default `json`) |
| **Metrics** → Mimir/Prometheus | `GET /metrics`: `http_requests_total{handler,method,status}`, `http_request_duration_seconds` histogram, `http_requests_inprogress`, Python process/GC metrics. `/health`, `/ready`, `/metrics` excluded. | — |
| **Traces** → Tempo | OpenTelemetry SDK, OTLP/HTTP (protobuf). Auto-instruments FastAPI (server spans), SQLAlchemy (DB spans) and botocore (SQS spans). The W3C `traceparent` is also injected into SQS message attributes so `boots` continues the trace. **Off unless an endpoint is set.** | `OTEL_EXPORTER_OTLP_ENDPOINT` (e.g. `http://alloy.observability:4318`), `OTEL_SERVICE_NAME` (default `dora`), other standard `OTEL_*` |
| **Request id** | Inbound `X-Request-ID` honoured, else minted; echoed on every response and present in logs. | — |
| **Health** | `GET /health` → liveness (process up). `GET /ready` → readiness, runs `SELECT 1`; `503` when the DB is unreachable. Point the readiness probe at `/ready`. | — |
