import json
import logging
import sys

import pytest

from app import observability
from app.main import app


async def test_health_is_static_ok(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_ready_checks_database(client):
    r = await client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok"}


async def test_metrics_endpoint_exposes_prometheus_text(client):
    await client.get("/rate-catalog")  # generate one measured request
    r = await client.get("/metrics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    body = r.text
    assert "http_requests_total" in body
    assert "http_request_duration_seconds" in body
    # probes/scrapes are excluded from RED metrics
    assert 'handler="/metrics"' not in body
    assert 'handler="/health"' not in body


async def test_request_id_is_minted_and_echoed(client):
    r = await client.get("/health")
    rid = r.headers.get("x-request-id")
    assert rid and len(rid) == 32


async def test_inbound_request_id_is_preserved(client):
    r = await client.get("/health", headers={"X-Request-ID": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"


async def test_access_log_is_structured_json(client, caplog):
    caplog.set_level(logging.INFO, logger="app.access")
    await client.get("/rate-catalog", headers={"X-Request-ID": "req-1"})
    records = [r for r in caplog.records if r.name == "app.access"]
    assert records, "expected one access log record"
    line = json.loads(observability.JsonFormatter().format(records[-1]))
    assert line["msg"] == "request"
    assert line["service"] == "dora"
    assert line["level"] == "info"
    assert line["http"]["method"] == "GET"
    assert line["http"]["path"] == "/rate-catalog"
    assert line["http"]["route"] == "/rate-catalog"
    assert line["http"]["status"] in (200, 401)
    assert isinstance(line["http"]["duration_ms"], float)


async def test_probe_paths_do_not_emit_access_logs(client, caplog):
    caplog.set_level(logging.INFO, logger="app.access")
    await client.get("/health")
    await client.get("/ready")
    await client.get("/metrics")
    assert not [r for r in caplog.records if r.name == "app.access"]


def test_json_formatter_merges_extra_and_exception():
    logger = logging.getLogger("app.test")
    try:
        raise ValueError("boom")
    except ValueError:
        record = logger.makeRecord(
            "app.test", logging.ERROR, __file__, 1, "failed %s", ("badly",), exc_info=sys.exc_info(),
            extra={"estimate_id": 7},
        )
    line = json.loads(observability.JsonFormatter().format(record))
    assert line["msg"] == "failed badly"
    assert line["estimate_id"] == 7
    assert "ValueError: boom" in line["exc"]
    assert "trace_id" not in line  # no active span → no trace fields


def test_sqs_trace_attributes_empty_without_active_span():
    # No SDK installed in tests → nothing to propagate, and the publisher
    # must not send an empty MessageAttributes dict (boto3 rejects it).
    assert observability.sqs_trace_attributes() == {}


def test_tracing_is_off_without_endpoint():
    from app.main import TRACING_ENABLED
    assert TRACING_ENABLED is False
