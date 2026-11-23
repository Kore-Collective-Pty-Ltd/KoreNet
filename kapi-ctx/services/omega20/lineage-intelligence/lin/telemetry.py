"""Best-effort OpenTelemetry configuration.

Telemetry is configured once at process start. Any failure to import or
initialise the OpenTelemetry stack is swallowed: observability must never take
the service down. When telemetry is disabled or the SDK is unavailable, the
functions are no-ops.
"""

from __future__ import annotations

import logging
from typing import Any

from .config import Settings

_LOGGER = logging.getLogger("lin.telemetry")
_CONFIGURED = False


def configure_telemetry(settings: Settings) -> None:
    """Configure OpenTelemetry tracing exactly once, best-effort."""

    global _CONFIGURED
    if _CONFIGURED or not settings.telemetry_enabled:
        return
    _CONFIGURED = True

    try:  # pragma: no cover - depends on optional runtime deps
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create(
            {
                "service.name": settings.service_name,
                "service.version": settings.service_version,
            }
        )
        provider = TracerProvider(resource=resource)

        exporter: Any = None
        if settings.appinsights_connection_string:
            try:
                from azure.monitor.opentelemetry.exporter import (
                    AzureMonitorTraceExporter,
                )

                exporter = AzureMonitorTraceExporter(
                    connection_string=settings.appinsights_connection_string
                )
            except Exception as exc:  # pragma: no cover
                _LOGGER.warning("azure monitor exporter unavailable: %s", exc)
                exporter = None

        if exporter is None and settings.otel_exporter_endpoint:
            try:
                from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                    OTLPSpanExporter,
                )

                exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_endpoint)
            except Exception as exc:  # pragma: no cover
                _LOGGER.warning("otlp exporter unavailable: %s", exc)
                exporter = None

        if exporter is not None:
            provider.add_span_processor(BatchSpanProcessor(exporter))

        trace.set_tracer_provider(provider)
    except Exception as exc:  # pragma: no cover
        _LOGGER.warning("telemetry configuration skipped: %s", exc)


def instrument_fastapi(app: Any) -> None:
    """Instrument a FastAPI application, best-effort."""

    try:  # pragma: no cover - depends on optional runtime deps
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)
    except Exception as exc:  # pragma: no cover
        _LOGGER.warning("fastapi instrumentation skipped: %s", exc)
