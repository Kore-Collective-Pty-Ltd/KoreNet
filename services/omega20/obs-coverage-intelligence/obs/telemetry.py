"""OpenTelemetry / Azure Monitor telemetry configuration.

Telemetry is best-effort and guarded: configuration runs once, and any missing
optional dependency or misconfiguration is logged and skipped rather than crashing
the service. FastAPI instrumentation is likewise wrapped so a missing exporter never
breaks request handling.
"""

from __future__ import annotations

import json
import logging

from .config import Settings

_LOG = logging.getLogger("omega20.obs.telemetry")

_CONFIGURED = False


def configure_telemetry(settings: Settings) -> None:
    """Configure the tracer provider once, if telemetry is enabled."""

    global _CONFIGURED
    if _CONFIGURED:
        return
    if not settings.telemetry_enabled:
        _LOG.info(json.dumps({"event": "omega20.obs.telemetry.disabled"}))
        _CONFIGURED = True
        return
    try:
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
            from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter

            exporter = AzureMonitorTraceExporter(
                connection_string=settings.applicationinsights_connection_string
            )
        elif settings.otel_exporter_otlp_endpoint:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )

            exporter = OTLPSpanExporter(
                endpoint=settings.otel_exporter_otlp_endpoint
            )

        if exporter is not None:
            provider.add_span_processor(BatchSpanProcessor(exporter))
            trace.set_tracer_provider(provider)
            _LOG.info(json.dumps({"event": "omega20.obs.telemetry.configured"}))
        else:
            _LOG.info(
                json.dumps({"event": "omega20.obs.telemetry.no_exporter"})
            )
    except Exception as exc:  # noqa: BLE001 - telemetry must never crash the app
        _LOG.warning(
            json.dumps(
                {
                    "event": "omega20.obs.telemetry.error",
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            )
        )
    finally:
        _CONFIGURED = True


def instrument_fastapi(app: object) -> None:
    """Instrument the FastAPI app for tracing, guarded against import errors."""

    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)  # type: ignore[arg-type]
        _LOG.info(json.dumps({"event": "omega20.obs.telemetry.fastapi_instrumented"}))
    except Exception as exc:  # noqa: BLE001
        _LOG.info(
            json.dumps(
                {
                    "event": "omega20.obs.telemetry.fastapi_skipped",
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            )
        )
