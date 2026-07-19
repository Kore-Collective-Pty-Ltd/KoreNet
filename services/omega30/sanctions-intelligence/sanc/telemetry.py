"""Best-effort OpenTelemetry configuration. Never fatal on failure."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any

from .config import Settings

_configured = False


def _log(level: str, message: str, **fields: Any) -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "service": "omega30-sanctions-intelligence",
        "message": message,
    }
    record.update(fields)
    stream = sys.stderr if level in {"ERROR", "WARN"} else sys.stdout
    print(json.dumps(record, default=str), file=stream, flush=True)


def configure_telemetry(settings: Settings) -> None:
    """Configure OTel tracing exporters if endpoints are provided."""

    global _configured
    if _configured:
        return
    if not settings.otel_exporter_endpoint and not settings.app_insights_connection:
        _configured = True
        return
    try:  # pragma: no cover - optional dependency wiring
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create(
            {
                "service.name": settings.service_name,
                "service.version": settings.version,
            }
        )
        provider = TracerProvider(resource=resource)

        if settings.otel_exporter_endpoint:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )

            provider.add_span_processor(
                BatchSpanProcessor(
                    OTLPSpanExporter(endpoint=settings.otel_exporter_endpoint)
                )
            )
        if settings.app_insights_connection:
            from azure.monitor.opentelemetry.exporter import (
                AzureMonitorTraceExporter,
            )

            provider.add_span_processor(
                BatchSpanProcessor(
                    AzureMonitorTraceExporter(
                        connection_string=settings.app_insights_connection
                    )
                )
            )
        trace.set_tracer_provider(provider)
        _configured = True
        _log("INFO", "sanc.telemetry.configured")
    except Exception as exc:  # pragma: no cover - optional dependency
        _log("WARN", "sanc.telemetry.unavailable", error=str(exc))
        _configured = True


def instrument_fastapi(app: Any) -> None:
    """Instrument a FastAPI app for tracing (best-effort)."""

    try:  # pragma: no cover - optional dependency wiring
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)
    except Exception as exc:  # pragma: no cover
        _log("WARN", "sanc.telemetry.instrument_failed", error=str(exc))
