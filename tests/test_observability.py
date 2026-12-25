"""Observability tests: metrics, JSON logs and traces."""

import json
import logging

import pytest
from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from app.main import app
from app.observability import JsonFormatter

client = TestClient(app, raise_server_exceptions=False)
BUDGET = {"slo_percent": 99.9, "period_days": 30}


@pytest.fixture
def spans():
    """Keep every finished span in memory so the test can read it."""
    exporter = InMemorySpanExporter()
    trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(exporter))
    yield exporter
    exporter.clear()


def test_metrics_count_requests_by_route_template():
    client.post("/error-budget", json=BUDGET)
    body = client.get("/metrics").text
    assert 'http_requests_total{method="POST",path="/error-budget",status="200"}' in body
    assert 'http_request_duration_seconds_bucket{le="0.005",method="POST",path="/error-budget"}' in body


def test_unknown_urls_share_one_label():
    client.get("/does-not-exist-123")
    body = client.get("/metrics").text
    assert 'path="unmatched",status="404"' in body
    assert "does-not-exist-123" not in body  # raw URLs would explode the number of series


def test_500_errors_are_counted_logged_and_traced(monkeypatch, caplog, spans):
    monkeypatch.setenv("ENABLE_DEBUG_FAIL", "true")
    with caplog.at_level(logging.INFO, logger="slo-api"):
        assert client.get("/debug/fail").status_code == 500
    assert 'http_requests_total{method="GET",path="/debug/fail",status="500"}' in client.get("/metrics").text
    record = caplog.records[-1]
    assert record.levelname == "ERROR"
    assert record.exc_info is not None
    (span,) = spans.get_finished_spans()
    assert span.name == "GET /debug/fail"
    assert span.status.status_code == StatusCode.ERROR


def test_one_log_line_per_request_with_all_fields(caplog):
    with caplog.at_level(logging.INFO, logger="slo-api"):
        client.post("/error-budget", json=BUDGET)
    (record,) = caplog.records
    assert set(record.fields) == {"method", "path", "status", "duration_ms", "trace_id"}
    line = json.loads(JsonFormatter().format(record))
    assert line["level"] == "INFO"
    assert line["path"] == "/error-budget"
    assert "timestamp" in line


def test_probes_and_metrics_do_not_pollute_logs_and_traces(caplog, spans):
    with caplog.at_level(logging.INFO, logger="slo-api"):
        client.get("/healthz")
        client.get("/readyz")
        client.get("/metrics")
    assert caplog.records == []
    assert spans.get_finished_spans() == ()


def test_same_trace_id_in_log_header_and_spans(caplog, spans):
    with caplog.at_level(logging.INFO, logger="slo-api"):
        response = client.post("/error-budget", json=BUDGET)
    trace_id = caplog.records[-1].fields["trace_id"]
    assert response.headers["X-Trace-Id"] == trace_id
    finished = {span.name: span for span in spans.get_finished_spans()}
    assert set(finished) == {"compute_error_budget", "POST /error-budget"}
    for span in finished.values():
        assert format(span.context.trace_id, "032x") == trace_id
    assert finished["compute_error_budget"].parent.span_id == finished["POST /error-budget"].context.span_id
