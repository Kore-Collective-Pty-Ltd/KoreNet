"""OpenTelemetry configuration and FastAPI instrumentation.

Telemetry is best-effort: when the OTel SDK or exporters are unavailable the service
runs unchanged. Configuration happens exactly once per process.
"""

from __future__ import annotations

import logging

from .config import Settings

logger = logging.getLogger("ipi.telemetry")

_CONFIGURED = False


def configure_telemetry(settings: Settings) -> None:
    """Configure tracing exporters once. Safe to call repeatedly."""

    global _CONFIGURED
    if _CONFIGURED or not settings.telemetry_enabled:
        return

    try:  # pragma: no cover - depends on optional OTel install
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

        exporter = None
        if settings.applicationinsights_connection_string:
            try:
                from azure.monitor.opentelemetry.exporter import (
                    AzureMonitorTraceExporter,
                )

                exporter = AzureMonitorTraceExporter(
                    connection_string=(settings.applicationinsights_connection_string)
                )
            except ImportError:
                exporter = None
        if exporter is None and settings.otel_exporter_otlp_endpoint:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )

            exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)

        if exporter is not None:
            provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        _CONFIGURED = True
        logger.info("Telemetry configured for %s.", settings.service_name)
    except Exception as exc:  # noqa: BLE001 - telemetry must never crash the app
        logger.warning("Telemetry configuration skipped: %s", exc)


def instrument_fastapi(app) -> None:
    """Instrument a FastAPI application if the instrumentation is installed."""

    try:  # pragma: no cover - depends on optional OTel install
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)
    except Exception as exc:  # noqa: BLE001
        logger.warning("FastAPI instrumentation skipped: %s", exc)
