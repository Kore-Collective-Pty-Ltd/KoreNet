import type { CorrelationContext } from "../../src/core/contracts/correlation";
import {
  InMemoryTelemetrySink,
  TelemetryPublisher,
} from "../../src/infrastructure/telemetry/telemetryPublisher";

const clock = (() => {
  let t = Date.parse("2026-07-13T00:00:00.000Z");
  return { nowIso: () => new Date((t += 5)).toISOString() };
})();

const ctx: CorrelationContext = {
  correlationId: "COR-OBS",
  causationId: "COR-PARENT",
  actorRole: "operator",
  initiatedAt: "2026-07-13T00:00:00.000Z",
};

describe("TelemetryPublisher (universal correlation + observability)", () => {
  it("stamps source on counters + histograms", () => {
    const sink = new InMemoryTelemetrySink();
    const t = new TelemetryPublisher(sink, clock, "sim");
    t.counter("route.success", 1, { agentId: "a1" });
    t.histogram("route.latency", 12);
    expect(sink.metrics).toHaveLength(2);
    expect(sink.metrics[0]!.tags["source"]).toBe("sim");
    expect(sink.metrics[0]!.tags["agentId"]).toBe("a1");
    expect(sink.metrics[1]!.kind).toBe("histogram");
  });

  it("records a span carrying correlationId + causationId + actorRole", () => {
    const sink = new InMemoryTelemetrySink();
    const t = new TelemetryPublisher(sink, clock, "sim");
    const span = t.startSpan("routeToAgent", ctx);
    span.setTag("agentId", "a1");
    span.end();
    expect(sink.spans).toHaveLength(1);
    const s = sink.spans[0]!;
    expect(s.correlationId).toBe("COR-OBS");
    expect(s.tags["causationId"]).toBe("COR-PARENT");
    expect(s.tags["actorRole"]).toBe("operator");
    expect(s.tags["agentId"]).toBe("a1");
    expect(s.durationMs).toBeGreaterThanOrEqual(0);
  });

  it("captures a recorded error on the span", () => {
    const sink = new InMemoryTelemetrySink();
    const t = new TelemetryPublisher(sink, clock, "sim");
    const span = t.startSpan("op", ctx);
    span.recordError(new Error("boom"));
    span.end();
    expect(sink.spans[0]!.error).toBe("boom");
  });
});
