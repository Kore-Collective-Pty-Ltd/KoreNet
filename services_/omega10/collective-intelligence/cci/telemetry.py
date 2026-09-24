"""OpenTelemetry wiring (best-effort, non-fatal).

Configures tracing + metrics export to an OTLP endpoint or Azure Monitor when
configured. Never raises: observability failures must not degrade the service.
"""

from __future__ import annotations

import logging

from .config import Settings

_LOG = logging.getLogger("omega10.cci.telemetry")

_configured = False


def configure_telemetry(settings: Settings) -> None:
    global _configured
    if _configured:
        return
    _configured = True

    if not (settings.otel_exporter_endpoint or settings.app_insights_connection):
        return

    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create(
            {"service.name": settings.service_name, "service.version": settings.version}
        )
        provider = TracerProvider(resource=resource)

        if settings.app_insights_connection:
            try:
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
            except Exception as exc:  # pragma: no cover
                _LOG.warning("azure monitor exporter unavailable: %s", exc)

        if settings.otel_exporter_endpoint:
            try:
                from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                    OTLPSpanExporter,
                )

                provider.add_span_processor(
                    BatchSpanProcessor(
                        OTLPSpanExporter(endpoint=settings.otel_exporter_endpoint)
                    )
                )
            except Exception as exc:  # pragma: no cover
                _LOG.warning("otlp exporter unavailable: %s", exc)

        trace.set_tracer_provider(provider)
    except Exception as exc:  # pragma: no cover
        _LOG.warning("telemetry configuration skipped: %s", exc)


def instrument_fastapi(app) -> None:  # pragma: no cover
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)
    except Exception as exc:
        _LOG.warning("fastapi instrumentation skipped: %s", exc)
