/**
 * TelemetryPublisher — universal correlation + observability. Every metric and
 * span is stamped with the source and (for spans) the correlationId + causationId
 * + actorRole, so traces/metrics/logs all join on `correlationId`. The export
 * `TelemetrySink` is injected: in production wire it to OpenTelemetry ->
 * Application Insights + Event Hub; in tests use `InMemoryTelemetrySink`.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import type { Clock, TelemetryPort, TelemetrySpan } from "../../core/ports";

export interface MetricRecord {
  readonly kind: "counter" | "histogram";
  readonly name: string;
  readonly value: number;
  readonly tags: Record<string, string>;
  readonly at: string;
}

export interface SpanRecord {
  readonly name: string;
  readonly correlationId: string;
  readonly tags: Record<string, string | number | boolean>;
  readonly error?: string;
  readonly startedAt: string;
  readonly endedAt: string;
  readonly durationMs: number;
}

export interface TelemetrySink {
  metric(record: MetricRecord): void;
  span(record: SpanRecord): void;
}

/** Deterministic, in-memory sink for tests + the simulation harness. */
export class InMemoryTelemetrySink implements TelemetrySink {
  public readonly metrics: MetricRecord[] = [];
  public readonly spans: SpanRecord[] = [];
  metric(record: MetricRecord): void {
    this.metrics.push(record);
  }
  span(record: SpanRecord): void {
    this.spans.push(record);
  }
}

class PublishingSpan implements TelemetrySpan {
  private readonly tags: Record<string, string | number | boolean> = {};
  private errorMsg?: string;
  private readonly startedAt: string;

  constructor(
    private readonly name: string,
    private readonly ctx: CorrelationContext,
    private readonly clock: Clock,
    private readonly sink: TelemetrySink,
  ) {
    this.startedAt = clock.nowIso();
    // Universal correlation: the context is always on the span.
    this.tags["actorRole"] = ctx.actorRole;
    if (ctx.causationId) this.tags["causationId"] = ctx.causationId;
  }

  setTag(key: string, value: string | number | boolean): void {
    this.tags[key] = value;
  }

  recordError(error: Error): void {
    this.errorMsg = error.message;
  }

  end(): void {
    const endedAt = this.clock.nowIso();
    this.sink.span({
      name: this.name,
      correlationId: this.ctx.correlationId,
      tags: this.tags,
      ...(this.errorMsg ? { error: this.errorMsg } : {}),
      startedAt: this.startedAt,
      endedAt,
      durationMs: Math.max(0, Date.parse(endedAt) - Date.parse(this.startedAt)),
    });
  }
}

export class TelemetryPublisher implements TelemetryPort {
  constructor(
    private readonly sink: TelemetrySink,
    private readonly clock: Clock,
    private readonly source = "control-plane",
  ) {}

  counter(name: string, value: number, tags: Record<string, string> = {}): void {
    this.emit("counter", name, value, tags);
  }

  histogram(name: string, value: number, tags: Record<string, string> = {}): void {
    this.emit("histogram", name, value, tags);
  }

  startSpan(name: string, ctx: CorrelationContext): TelemetrySpan {
    return new PublishingSpan(name, ctx, this.clock, this.sink);
  }

  private emit(
    kind: "counter" | "histogram",
    name: string,
    value: number,
    tags: Record<string, string>,
  ): void {
    this.sink.metric({
      kind,
      name,
      value,
      tags: { source: this.source, ...tags },
      at: this.clock.nowIso(),
    });
  }
}
