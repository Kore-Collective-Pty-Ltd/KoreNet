"""OpenTelemetry wiring (traces + metrics) with an Azure Monitor exporter.

Best-effort; if OTel / Azure Monitor packages or config are absent, telemetry
is skipped without affecting the service. Returns a metrics facade with a
no-op fallback.
"""

from __future__ import annotations

import logging

from .config import Settings

_LOG = logging.getLogger("omega10.ekg.telemetry")


class Metrics:
    def __init__(self) -> None:
        self._queries = None
        self._latency = None
        self._fallback_queries = 0

    def bind(self, meter) -> None:
        self._queries = meter.create_counter(
            "ekg.queries", description="Graph queries served"
        )
        self._latency = meter.create_histogram(
            "ekg.query.latency_ms", unit="ms", description="Graph query latency"
        )

    def record_query(self, kind: str, latency_ms: float) -> None:
        if self._queries is not None:
            self._queries.add(1, {"kind": kind})
            self._latency.record(latency_ms, {"kind": kind})
        else:
            self._fallback_queries += 1

    @property
    def snapshot(self) -> dict:
        return {
            "queries": self._fallback_queries,
            "otelActive": self._queries is not None,
        }


def init_telemetry(settings: Settings, app) -> Metrics:
    metrics = Metrics()
    if not (settings.app_insights_connection or settings.otel_exporter_endpoint):
        return metrics
    try:
        from opentelemetry import metrics as otel_metrics
        from opentelemetry import trace
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider

        resource = Resource.create(
            {"service.name": settings.service_name, "service.version": settings.version}
        )
        trace.set_tracer_provider(TracerProvider(resource=resource))

        if settings.app_insights_connection:
            try:
                from azure.monitor.opentelemetry.exporter import (
                    AzureMonitorMetricExporter,
                    AzureMonitorTraceExporter,
                )
                from opentelemetry.sdk.metrics.export import (
                    PeriodicExportingMetricReader,
                )
                from opentelemetry.sdk.trace.export import BatchSpanProcessor

                trace.get_tracer_provider().add_span_processor(
                    BatchSpanProcessor(
                        AzureMonitorTraceExporter(
                            connection_string=settings.app_insights_connection
                        )
                    )
                )
                reader = PeriodicExportingMetricReader(
                    AzureMonitorMetricExporter(
                        connection_string=settings.app_insights_connection
                    )
                )
                otel_metrics.set_meter_provider(
                    MeterProvider(resource=resource, metric_readers=[reader])
                )
            except Exception as exc:
                _LOG.warning("Azure Monitor exporter unavailable: %s", exc)
                otel_metrics.set_meter_provider(MeterProvider(resource=resource))
        else:
            otel_metrics.set_meter_provider(MeterProvider(resource=resource))

        FastAPIInstrumentor.instrument_app(app)
        metrics.bind(otel_metrics.get_meter(settings.service_name))
    except Exception as exc:
        _LOG.warning("Telemetry init skipped: %s", exc)
    return metrics
