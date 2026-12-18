"""OpenTelemetry wiring (traces + metrics) with an Azure Monitor exporter.

Best-effort; if OTel / Azure Monitor packages or config are absent, telemetry
is skipped without affecting the service. Returns a metrics facade with a
no-op fallback.
"""

from __future__ import annotations

import logging

from .config import Settings

_LOG = logging.getLogger("omega10.shi.telemetry")


class Metrics:
    def __init__(self) -> None:
        self._reports = None
        self._latency = None
        self._unhealthy = None
        self._fallback_reports = 0

    def bind(self, meter) -> None:
        self._reports = meter.create_counter(
            "shi.reports.generated", description="Health reports generated"
        )
        self._latency = meter.create_histogram(
            "shi.report.latency_ms", unit="ms", description="Report generation latency"
        )
        self._unhealthy = meter.create_up_down_counter(
            "shi.services.unhealthy", description="Unhealthy services in last report"
        )

    def record_report(self, latency_ms: float, unhealthy: int) -> None:
        if self._reports is not None:
            self._reports.add(1)
            self._latency.record(latency_ms)
            self._unhealthy.add(unhealthy)
        else:
            self._fallback_reports += 1

    @property
    def snapshot(self) -> dict:
        return {
            "reportsGenerated": self._fallback_reports,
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
    except Exception as exc:
        _LOG.warning("Telemetry init skipped: %s", exc)
    return metrics
