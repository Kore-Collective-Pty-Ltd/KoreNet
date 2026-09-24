import { EventTypes } from "../../src/core/contracts/events";
import { validateEnvelope, PayloadSchemas } from "../../src/events/schemaRegistry";

function envelope(type: string, payload: unknown) {
  return {
    id: "e1",
    type,
    specVersion: "1.0",
    source: "test",
    correlationId: "c1",
    actorRole: "operator",
    occurredAt: "2026-07-13T00:00:00.000Z",
    payload,
  };
}

describe("schema registry", () => {
  it("has a payload schema for every EventType", () => {
    for (const t of Object.values(EventTypes)) {
      expect(PayloadSchemas[t]).toBeDefined();
    }
  });

  it("accepts a well-formed envelope", () => {
    const res = validateEnvelope(
      envelope(EventTypes.AgentTaskRouted, { agentId: "a1", capability: "settle" }),
    );
    expect(res.ok).toBe(true);
  });

  it("rejects an unknown event type", () => {
    const res = validateEnvelope(envelope("not.a.real.event", {}));
    expect(res.ok).toBe(false);
    expect(res.errors.join()).toContain("unknown event type");
  });

  it("rejects a malformed payload", () => {
    const res = validateEnvelope(
      envelope(EventTypes.FleetQueried, { agentCount: "many" }),
    );
    expect(res.ok).toBe(false);
    expect(res.errors.join()).toContain("payload.agentCount");
  });

  it("rejects a missing correlationId", () => {
    const e = envelope(EventTypes.FleetQueried, { agentCount: 1 });
    // @ts-expect-error intentionally break the envelope
    delete e.correlationId;
    expect(validateEnvelope(e).ok).toBe(false);
  });
});
