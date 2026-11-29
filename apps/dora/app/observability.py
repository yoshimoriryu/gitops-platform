"""Observability wiring for the Grafana LGTM stack.

Three signals, all standard, none tied to a specific backend:

* **Logs → Loki**: one JSON object per line on stdout. Every line carries
  ``service``, ``level``, ``logger``, ``msg`` and, when available,
  ``request_id`` and the active span's ``trace_id``/``span_id`` so Loki and
  Tempo can be joined in Grafana. The uvicorn access log is replaced by our
  own structured access line (method, route, status, duration_ms).
* **Metrics → Mimir/Prometheus**: ``GET /metrics`` via
  prometheus-fastapi-instrumentator (``http_requests_total``,
  ``http_request_duration_seconds`` ... per handler/method/status).
* **Traces → Tempo**: OpenTelemetry SDK exporting OTLP/HTTP (protobuf).
  Enabled only when ``OTEL_EXPORTER_OTLP_ENDPOINT`` is set; otherwise the
  no-op tracer stays active (tests, local compose). FastAPI, SQLAlchemy and
  botocore are auto-instrumented; the trace context is also injected into
  SQS message attributes so ``boots`` continues the same trace.
"""
from __future__ import annotations

import contextvars
import json
import logging
import logging.config
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from opentelemetry import trace
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="")

# Paths that are probe/scrape noise: no access log, no span, no RED metric.
NOISE_PATHS = ("/health", "/ready", "/metrics")

_service_name = "dora"

# Standard LogRecord attributes; anything else passed via ``extra=`` is
# treated as a structured field and merged into the JSON line.
_RESERVED = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "service": _service_name,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if rid := request_id_var.get():
            payload["request_id"] = rid
        ctx = trace.get_current_span().get_span_context()
        if ctx.is_valid:
            payload["trace_id"] = format(ctx.trace_id, "032x")
            payload["span_id"] = format(ctx.span_id, "016x")
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    """Human-friendly variant for local development (LOG_FORMAT=text)."""

    def __init__(self) -> None:
        super().__init__("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        if rid := request_id_var.get():
            base += f" request_id={rid}"
        ctx = trace.get_current_span().get_span_context()
        if ctx.is_valid:
            base += f" trace_id={ctx.trace_id:032x}"
        return base


def configure_logging(level: str = "INFO", fmt: str = "json", service: str = "dora") -> None:
    global _service_name
    _service_name = service
    formatter = "json" if fmt.lower() == "json" else "text"
    level = level.upper()
    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {"()": f"{__name__}.JsonFormatter"},
            "text": {"()": f"{__name__}.TextFormatter"},
        },
        "handlers": {
            "stdout": {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
                "formatter": formatter,
            },
        },
        "root": {"level": level, "handlers": ["stdout"]},
        "loggers": {
            "uvicorn": {"level": level, "handlers": ["stdout"], "propagate": False},
            "uvicorn.error": {"level": level, "handlers": ["stdout"], "propagate": False},
            # Replaced by RequestContextMiddleware's structured access line.
            "uvicorn.access": {"level": "CRITICAL", "handlers": [], "propagate": False},
            "app": {"level": level, "handlers": ["stdout"], "propagate": False},
        },
    })


class RequestContextMiddleware:
    """Pure-ASGI middleware: request id, X-Request-ID echo, access log.

    Honors an inbound ``X-Request-ID`` (ALB / maps can set one) or mints a
    uuid4 hex. Exceptions are logged with the request context then re-raised
    so Starlette's ServerErrorMiddleware still produces the 500.
    """

    def __init__(self, app: ASGIApp, logger_name: str = "app.access") -> None:
        self.app = app
        self.log = logging.getLogger(logger_name)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        request_id = headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        status = {"code": 0}
        start = time.perf_counter()

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                MutableHeaders(scope=message).append("X-Request-ID", request_id)
            await send(message)

        path = scope.get("path", "")
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            status["code"] = status["code"] or 500
            self.log.exception(
                "unhandled exception",
                extra={"http": self._http_fields(scope, status["code"], start), "path": path},
            )
            raise
        finally:
            if not path.startswith(NOISE_PATHS):
                self.log.info("request", extra={"http": self._http_fields(scope, status["code"], start)})
            request_id_var.reset(token)

    @staticmethod
    def _http_fields(scope: Scope, status_code: int, start: float) -> dict[str, Any]:
        route = scope.get("route")
        client = scope.get("client") or ("", 0)
        return {
            "method": scope.get("method"),
            "path": scope.get("path"),
            # Templated route (e.g. /estimates/{id}) once routing has happened.
            "route": getattr(route, "path", None),
            "status": status_code,
            "duration_ms": round((time.perf_counter() - start) * 1000, 2),
            "client_ip": client[0],
            "user_agent": Headers(scope=scope).get("user-agent"),
        }


def setup_metrics(app) -> None:
    from prometheus_fastapi_instrumentator import Instrumentator

    Instrumentator(
        should_group_status_codes=False,
        should_ignore_untemplated=False,
        excluded_handlers=[f"^{p}$" for p in NOISE_PATHS],
        inprogress_name="http_requests_inprogress",
        inprogress_labels=True,
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


def setup_tracing(app, engine, *, service: str, environment: str, endpoint: str) -> bool:
    """Install the OTel SDK when an OTLP endpoint is configured.

    Returns True when tracing is live. Without an endpoint nothing is
    installed and ``trace.get_current_span()`` stays INVALID_SPAN, which the
    formatter treats as "no trace fields".
    """
    if not endpoint:
        return False

    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.botocore import BotocoreInstrumentor
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    resource = Resource.create({
        "service.name": service,
        "deployment.environment": environment,
    })
    provider = TracerProvider(resource=resource)
    # Exporter reads OTEL_EXPORTER_OTLP_ENDPOINT / _HEADERS / _TIMEOUT itself.
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app, excluded_urls=",".join(NOISE_PATHS))
    SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)
    BotocoreInstrumentor().instrument()
    return True


def shutdown_tracing() -> None:
    provider = trace.get_tracer_provider()
    shutdown = getattr(provider, "shutdown", None)
    if callable(shutdown):
        shutdown()


def sqs_trace_attributes() -> dict[str, dict[str, str]]:
    """W3C trace context as SQS ``MessageAttributes`` for the boots consumer."""
    from opentelemetry.propagate import inject

    carrier: dict[str, str] = {}
    inject(carrier)
    return {k: {"DataType": "String", "StringValue": v} for k, v in carrier.items() if v}
