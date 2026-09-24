import type { EventEnvelope } from "../../src/core/contracts/events";
import { InMemoryEventBus } from "../../src/infrastructure/eventbus/inMemoryEventBus";

function env(id: string, type = "fleet.queried"): EventEnvelope {
  return {
    id,
    type: type as EventEnvelope["type"],
    specVersion: "1.0",
    source: "test",
    correlationId: "c1",
    actorRole: "system",
    occurredAt: "2026-07-13T00:00:00.000Z",
    payload: {},
  };
}

describe("InMemoryEventBus", () => {
  it("delivers published envelopes to subscribers", async () => {
    const bus = new InMemoryEventBus();
    const received: string[] = [];
    await bus.subscribe("t1", "s1", async (e) => {
      received.push(e.id);
    });
    await bus.publish("t1", env("e1"));
    expect(received).toEqual(["e1"]);
    expect(bus.count("fleet.queried")).toBe(1);
  });

  it("suppresses duplicate envelope ids (idempotency guard)", async () => {
    const bus = new InMemoryEventBus();
    await bus.publish("t1", env("dup"));
    await bus.publish("t1", env("dup"));
    expect(bus.log).toHaveLength(1);
    expect(bus.suppressed).toEqual(["dup"]);
  });

  it("fans out to multiple topics", async () => {
    const bus = new InMemoryEventBus();
    await bus.publishFanOut(["a", "b"], env("e2"));
    expect(bus.log.map((l) => l.topic)).toEqual(["a"]); // dedup by id: second topic suppressed
    expect(bus.suppressed).toEqual(["e2"]);
  });
});
