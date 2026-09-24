"""OpenTelemetry wiring (traces + metrics) with an Azure Monitor exporter.

Best-effort: if OpenTelemetry / Azure Monitor packages or configuration are
absent, telemetry initialisation is skipped without affecting the service.
Returns a lightweight metrics facade the app uses to record counters and
histograms regardless of whether an SDK backend is active.
"""

from __future__ import annotations

import logging
from typing import Optional

from .config import Settings

_LOG = logging.getLogger("omega10.sie.telemetry")


class Metrics:
    """Facade over OTel instruments with a no-op fallback."""

    def __init__(self) -> None:
        self._reports = None
        self._latency = None
        self._errors = None
        self._fallback_reports = 0
        self._fallback_errors = 0

    def bind(self, meter) -> None:
        self._reports = meter.create_counter(
            "sie.reports.generated", description="Intelligence reports generated"
        )
        self._latency = meter.create_histogram(
            "sie.report.latency_ms", unit="ms", description="Report generation latency"
        )
        self._errors = meter.create_counter(
            "sie.errors", description="SIE errors routed to the error topic"
        )

    def record_report(self, latency_ms: float, window: str) -> None:
        if self._reports is not None:
            self._reports.add(1, {"window": window})
            self._latency.record(latency_ms, {"window": window})
        else:
            self._fallback_reports += 1

    def record_error(self, code: str) -> None:
        if self._errors is not None:
            self._errors.add(1, {"code": code})
        else:
            self._fallback_errors += 1

    @property
    def snapshot(self) -> dict:
        return {
            "reportsGenerated": self._fallback_reports,
            "errors": self._fallback_errors,
            "otelActive": self._reports is not None,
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
    except Exception as exc:  # telemetry is optional
        _LOG.warning("Telemetry init skipped: %s", exc)
    return metrics
