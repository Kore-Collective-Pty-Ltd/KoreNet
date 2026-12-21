import type { CorrelationContext } from "../../src/core/contracts/correlation";
import {
  GraphMessageClient,
  GraphMessageError,
  type GraphHttpResponse,
  type GraphTransport,
} from "../../src/infrastructure/graph/graphMessageClient";

const ctx: CorrelationContext = {
  correlationId: "COR-1",
  actorRole: "system",
  initiatedAt: "2026-07-13T00:00:00.000Z",
};

class FakeTransport implements GraphTransport {
  public calls: Array<{ url: string; headers: Record<string, string>; body: unknown }> = [];
  constructor(private readonly status: number) {}
  async post(url: string, headers: Record<string, string>, body: unknown): Promise<GraphHttpResponse> {
    this.calls.push({ url, headers, body });
    return { status: this.status, body: {} };
  }
}

function client(status: number) {
  const transport = new FakeTransport(status);
  const c = new GraphMessageClient({
    baseUrl: "https://graph.test/v1.0",
    teamId: "team-1",
    tokenProvider: async () => "graph-token",
    transport,
  });
  return { c, transport };
}

describe("GraphMessageClient", () => {
  it("posts a channel message with correlationId in header and body", async () => {
    const { c, transport } = client(201);
    await c.postChannelMessage(ctx, "chan-1", "hello");
    const call = transport.calls[0]!;
    expect(call.url).toContain("/teams/team-1/channels/chan-1/messages");
    expect(call.headers["x-korenet-correlation-id"]).toBe("COR-1");
    expect(JSON.stringify(call.body)).toContain("COR-1");
  });

  it("embeds correlationId into an adaptive card", async () => {
    const { c, transport } = client(201);
    await c.postAdaptiveCard(ctx, "chan-1", { type: "AdaptiveCard" });
    expect(JSON.stringify(transport.calls[0]!.body)).toContain("COR-1");
  });

  it("throws GraphMessageError on a non-2xx response", async () => {
    const { c } = client(429);
    await expect(c.postChannelMessage(ctx, "chan-1", "x")).rejects.toThrow(
      GraphMessageError,
    );
  });
});
