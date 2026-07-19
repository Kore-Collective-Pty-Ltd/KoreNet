"""Best-effort OpenTelemetry wiring for the Autonomous Incident Commander.

Never raises; a telemetry failure must not break the read-only, propose-only
incident service itself.
"""

from __future__ import annotations

import logging

from .config import Settings

_LOG = logging.getLogger("omega10.aic.telemetry")


def configure_telemetry(settings: Settings) -> None:
    if not settings.otel_exporter_endpoint and not settings.app_insights_connection:
        return
    try:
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
            except Exception:  # pragma: no cover - optional dependency
                pass

        trace.set_tracer_provider(provider)
    except Exception as exc:  # pragma: no cover - best effort
        _LOG.info("telemetry_disabled: %s", exc)


def instrument_fastapi(app: object) -> None:
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)  # type: ignore[arg-type]
    except Exception as exc:  # pragma: no cover - best effort
        _LOG.info("fastapi_instrumentation_disabled: %s", exc)
