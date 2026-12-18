import type { EventEnvelope } from "../../src/core/contracts/events";
import {
  EventGridPublisher,
  EventGridError,
  type EventGridHttpResponse,
  type EventGridTransport,
} from "../../src/infrastructure/eventgrid/eventGridPublisher";

function env(): EventEnvelope {
  return {
    id: "e1",
    type: "workflow.state.changed",
    specVersion: "1.0",
    source: "wf",
    correlationId: "COR-9",
    causationId: "COR-8",
    actorRole: "operator",
    occurredAt: "2026-07-13T00:00:00.000Z",
    payload: { from: "a", to: "b", event: "go" },
  };
}

class FakeTransport implements EventGridTransport {
  public calls: Array<{ url: string; headers: Record<string, string>; body: unknown }> = [];
  constructor(private readonly status: number) {}
  async post(url: string, headers: Record<string, string>, body: unknown): Promise<EventGridHttpResponse> {
    this.calls.push({ url, headers, body });
    return { status: this.status };
  }
}

describe("EventGridPublisher", () => {
  it("wraps the envelope in the Event Grid schema with correlationId", async () => {
    const transport = new FakeTransport(200);
    const pub = new EventGridPublisher({
      endpoint: "https://topic.eventgrid.azure.net/api/events",
      keyProvider: async () => "sas-key",
      transport,
    });
    await pub.publishDomainEvent(env());
    const call = transport.calls[0]!;
    expect(call.headers["aeg-sas-key"]).toBe("sas-key");
    expect(call.headers["x-korenet-correlation-id"]).toBe("COR-9");
    const grid = call.body as Array<{ eventType: string; data: { correlationId: string } }>;
    expect(grid[0]!.eventType).toBe("workflow.state.changed");
    expect(grid[0]!.data.correlationId).toBe("COR-9");
  });

  it("throws EventGridError on a non-2xx response", async () => {
    const pub = new EventGridPublisher({
      endpoint: "https://topic.eventgrid.azure.net/api/events",
      keyProvider: async () => "k",
      transport: new FakeTransport(500),
    });
    await expect(pub.publishDomainEvent(env())).rejects.toThrow(EventGridError);
  });
});
