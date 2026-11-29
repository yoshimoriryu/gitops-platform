# boots — Procal email worker

`boots` is the email worker for **Procal** (Project Cost Calculator), an internal tool for building, submitting, and approving project cost estimates. It is a headless Go service that consumes messages from an AWS SQS queue and sends transactional emails over SMTP. It serves no business traffic — it only reads the queue and sends mail. The only HTTP it exposes is an observability port (`:8080`, `/health` + `/metrics`).

Upstream, the backend (`dora`, FastAPI) publishes email events to SQS as part of the auth and approval flows; `boots` turns those events into emails.

```
dora ──publish──▶ SQS queue ──poll──▶ boots ──SMTP──▶ recipient inbox
```

## Features

- **`login_code`** — emails the 6-digit email-OTP login code (plain text, no link).
- **`approval_request`** — notifies an approver that a PM has submitted an estimate for review.
- **`approval_decision`** — notifies the PM that their estimate was approved or rejected, with the comment and a link to the estimate.
- **SQS long-polling** — pulls up to 10 messages per poll with a 20s wait, dispatching each by its `type` field.
- **SMTP over STARTTLS** — sends mail with credentials loaded from AWS Secrets Manager.
- **At-least-once delivery** — a message is deleted only after a successful send; failures are left on the queue for redelivery and eventual DLQ routing.
- **Graceful shutdown** — `SIGINT`/`SIGTERM` cancels the consumer loop, flushes pending spans and exits cleanly.
- **Observable** — JSON logs, Prometheus metrics and OpenTelemetry traces; see [Observability](#observability).

## Directory structure

```
cmd/boots/main.go        Entry point — wires config, sender, handler, consumer
internal/config          Env + AWS Secrets Manager loading
internal/consumer        SQS long-poll loop, delete-on-success
internal/handler         JSON message decode + dispatch by type
internal/email           SMTP send + per-type message templates
internal/obs             slog JSON logger, Prometheus registry, OTel tracing, /health + /metrics server
```

## Observability

boots is wired for the Grafana LGTM stack (Loki, Grafana, Tempo, Mimir). Nothing in the app
talks to those backends directly; it emits standard signals that a collector (Grafana Alloy,
the OTel Collector, Prometheus, Promtail) picks up.

| Signal | How | Configure |
|---|---|---|
| **Logs** → Loki | JSON lines on stdout via `log/slog`. Fields: `ts`, `level`, `msg`, `service`, `message_id`, `err`, `duration_ms`, plus `trace_id`/`span_id` when a span is active. Recipient addresses and login codes are never logged. | `LOG_LEVEL` = `debug`\|`info`\|`warn`\|`error` (default `info`) |
| **Metrics** → Mimir/Prometheus | `GET /metrics` on `HTTP_ADDR` (default `:8080`, the port the Helm chart already names `health`). Go runtime + process collectors plus: `boots_messages_received_total`, `boots_messages_handled_total{type,outcome}`, `boots_handle_duration_seconds{type}`, `boots_smtp_send_duration_seconds{outcome}`, `boots_sqs_errors_total{op}`. | `HTTP_ADDR` |
| **Traces** → Tempo | OpenTelemetry SDK, OTLP/HTTP (protobuf) exporter. One `sqs.process` consumer span per message, continuing the trace dora started (W3C `traceparent` read from SQS message attributes), with a child `smtp.send` client span. **Disabled unless an endpoint is set** — no exporter, no network calls, which is what tests and local compose want. | `OTEL_EXPORTER_OTLP_ENDPOINT` (e.g. `http://alloy.observability:4318`), `OTEL_SERVICE_NAME` (default `boots`), any other standard `OTEL_*` variable |
| **Health** | `GET /health` → `200 {"status":"ok"}`. Used by the chart's liveness/readiness probes. | — |

Quick local check:

```bash
curl -s localhost:8080/health
curl -s localhost:8080/metrics | grep ^boots_
```

## Run locally with Docker (no AWS)

boots can run fully locally with zero AWS resources: [ElasticMQ](https://github.com/softwaremill/elasticmq) stands in for SQS (same wire protocol, so the only difference is the `AWS_ENDPOINT_URL` override) and [Mailpit](https://github.com/axllent/mailpit) catches outgoing mail instead of a real relay. You only need Docker.

Notes on the environment variables below:

- The AWS credentials are dummies — the SDK requires non-empty values, ElasticMQ ignores them.
- `SMTP_USERNAME`/`SMTP_PASSWORD` are dummies too: non-empty values skip the AWS Secrets Manager lookup in `config.Load`. They are never sent to Mailpit, because boots only authenticates over an encrypted connection and Mailpit doesn't offer STARTTLS by default.
- `000000000000` in the queue URL is ElasticMQ's fixed dummy account ID.

```bash
# 1. Shared network so the containers can reach each other by name
docker network create procal-local

# 2. ElasticMQ (SQS stand-in) — elasticmq.conf pre-creates the queue
docker run -d --name elasticmq --network procal-local -p 9324:9324 \
  -v "$PWD/elasticmq.conf:/opt/elasticmq.conf:ro" \
  softwaremill/elasticmq-native:1.6.5

# 3. Mailpit (mail catcher) — SMTP on 1025, web UI on 8025
docker run -d --name mailpit --network procal-local \
  -p 1025:1025 -p 8025:8025 axllent/mailpit:v1.30

# 4. Build and run boots
docker build -t procal-boots:dev .
docker run -d --name boots --network procal-local \
  -e APP_ENV=development \
  -e AWS_REGION=ap-southeast-3 \
  -e AWS_ENDPOINT_URL=http://elasticmq:9324 \
  -e AWS_ACCESS_KEY_ID=local \
  -e AWS_SECRET_ACCESS_KEY=local \
  -e SQS_QUEUE_URL=http://elasticmq:9324/000000000000/boots-notifications \
  -e SMTP_HOST=mailpit \
  -e SMTP_PORT=1025 \
  -e SMTP_USERNAME=local \
  -e SMTP_PASSWORD=local \
  -e SMTP_FROM_ADDRESS=no-reply@procal.local \
  -e "SMTP_FROM_NAME=Procal (local)" \
  -e MAPS_URL=http://localhost:5173 \
  procal-boots:dev

# 5. Drop a test message on the queue
docker run --rm --network procal-local \
  -e AWS_ACCESS_KEY_ID=local -e AWS_SECRET_ACCESS_KEY=local \
  -e AWS_DEFAULT_REGION=ap-southeast-3 \
  amazon/aws-cli:2.17.16 sqs send-message \
  --endpoint-url http://elasticmq:9324 \
  --queue-url http://elasticmq:9324/000000000000/boots-notifications \
  --message-body '{"type":"login_code","to":"you@procal.local","name":"You","code":"123456"}'
```

Open **http://localhost:8025** — the login-code email should be waiting in Mailpit.

Tear down when done:

```bash
docker rm -f boots mailpit elasticmq
docker network rm procal-local
```

(`docker-compose.yml` wraps these same steps into one `docker compose up --build`, if you prefer. It uses the same `procal-local` network name, so tear one flow down fully — including the network — before starting the other: compose refuses to adopt a manually created network, and `docker network create` fails while the compose-owned one exists.)
