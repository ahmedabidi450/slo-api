"""Metrics (Prometheus), JSON logs and traces (OpenTelemetry) for every request."""

import json
import logging
import os
import sys
import time
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request duration", ["method", "path"])
QUIET_PATHS = {"/metrics", "/healthz", "/readyz"}  # probes and scrapes: no logs, no traces
# FastAPI makes one span per request by itself; skip the quiet paths and its inner spans
TELEMETRY = {"exclude": lambda scope: scope.get("path") in QUIET_PATHS, "operation_spans": False}

logger = logging.getLogger("slo-api")
tracer = trace.get_tracer("slo-api")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(), "level": record.levelname}
        entry |= {"message": record.getMessage(), **getattr(record, "fields", {})}
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def setup(app: FastAPI) -> None:
    provider = TracerProvider(resource=Resource.create({"service.name": "slo-api"}))
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):  # no address: traces are made but not sent
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.middleware("http")
    async def observe(request: Request, call_next) -> Response:
        if request.url.path in QUIET_PATHS:
            return await call_next(request)
        start, error = time.perf_counter(), None
        try:
            response = await call_next(request)
        except Exception as exc:  # unhandled error: answer 500, keep the exception for the log
            error, response = exc, JSONResponse({"detail": "Internal Server Error"}, status_code=500)
        duration = time.perf_counter() - start
        path = getattr(request.scope.get("route"), "path", "unmatched")  # route template, never the raw URL
        trace_id = format(trace.get_current_span().get_span_context().trace_id, "032x")  # FastAPI's request span
        REQUESTS.labels(request.method, path, str(response.status_code)).inc()
        LATENCY.labels(request.method, path).observe(duration)
        fields = {"method": request.method, "path": path, "status": response.status_code}
        fields |= {"duration_ms": round(duration * 1000, 2), "trace_id": trace_id}
        level = logging.ERROR if response.status_code >= 500 else logging.INFO
        logger.log(level, "request", extra={"fields": fields}, exc_info=error)
        response.headers["X-Trace-Id"] = trace_id
        return response
