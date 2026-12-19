<<<<<<< origin/main
"""OpenTelemetry tracing and metrics setup for ESSL services."""

from __future__ import annotations

from essl_common.config import get_settings
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    ConsoleMetricExporter,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter


def setup_telemetry(service_name: str | None = None) -> trace.Tracer:
    settings = get_settings()
    svc = service_name or settings.otel_service_name

    resource = Resource.create(
        {"service.name": svc, "deployment.environment": settings.essl_env}
    )

    if settings.otel_exporter == "console":
        span_exporter = ConsoleSpanExporter()
        metric_exporter = ConsoleMetricExporter()
    else:
        span_exporter = OTLPSpanExporter()
        metric_exporter = OTLPMetricExporter()

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)

    metric_reader = PeriodicExportingMetricReader(
        metric_exporter, export_interval_millis=30000
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    return trace.get_tracer(svc)


def get_tracer(name: str | None = None) -> trace.Tracer:
    return trace.get_tracer(name or "essl")


def get_meter(name: str | None = None) -> metrics.Meter:
    return metrics.get_meter(name or "essl")
=======
"""OpenTelemetry tracing and metrics setup for ESSL services."""

from __future__ import annotations

from essl_common.config import get_settings
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    ConsoleMetricExporter,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter


def setup_telemetry(service_name: str | None = None) -> trace.Tracer:
    settings = get_settings()
    svc = service_name or settings.otel_service_name

    resource = Resource.create(
        {"service.name": svc, "deployment.environment": settings.essl_env}
    )

    if settings.otel_exporter == "console":
        span_exporter = ConsoleSpanExporter()
        metric_exporter = ConsoleMetricExporter()
    else:
        span_exporter = OTLPSpanExporter()
        metric_exporter = OTLPMetricExporter()

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)

    metric_reader = PeriodicExportingMetricReader(
        metric_exporter, export_interval_millis=30000
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    return trace.get_tracer(svc)


def get_tracer(name: str | None = None) -> trace.Tracer:
    return trace.get_tracer(name or "essl")


def get_meter(name: str | None = None) -> metrics.Meter:
    return metrics.get_meter(name or "essl")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
