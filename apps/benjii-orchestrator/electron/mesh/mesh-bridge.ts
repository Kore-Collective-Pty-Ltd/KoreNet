import { McpManager } from '../mcp/manager.js';

export interface MeshEvent {
  ts: string;
  topic: string;
  severity?: string;
  correlationId?: string;
  summary: string;
  raw?: unknown;
}

/**
 * Streams the live KoreNet mesh into the orchestrator by non-destructively
 * peeking the configured Service Bus / Graph topics via the eventbus MCP server.
 * Peek-only: never completes/abandons messages (no side effects on the bus).
 */
export class MeshBridge {
  private timer?: NodeJS.Timeout;
  private readonly mcp: McpManager;
  private readonly topics: string[];
  private readonly pollMs: number;
  private readonly onEvent: (evt: MeshEvent) => void;
  private running = false;

  constructor(opts: { mcp: McpManager; topics: string[]; pollSeconds: number; onEvent: (evt: MeshEvent) => void }) {
    this.mcp = opts.mcp;
    this.topics = opts.topics;
    this.pollMs = Math.max(5, opts.pollSeconds) * 1000;
    this.onEvent = opts.onEvent;
  }

  start(): void {
    if (this.running) return;
    this.running = true;
    void this.poll();
    this.timer = setInterval(() => void this.poll(), this.pollMs);
  }

  stop(): void {
    this.running = false;
    if (this.timer) clearInterval(this.timer);
  }

  private async poll(): Promise<void> {
    const eventbus = this.mcp.listServers().find((s) => s.spec.id === 'eventbus');
    if (!eventbus || eventbus.status !== 'connected') return;
    const peekTool = eventbus.tools.find((t) => t.name === 'eventbus_peek');
    if (!peekTool) return;

    for (const topic of this.topics) {
      try {
        const result = (await this.mcp.callTool('eventbus', 'eventbus_peek', {
          topic,
          maxMessages: 5,
        })) as { content?: Array<{ type: string; text?: string }> };
        const text = result?.content?.map((c) => c.text).join('\n') ?? '';
        if (text.trim()) {
          this.onEvent({
            ts: new Date().toISOString(),
            topic,
            summary: text.slice(0, 400),
            raw: result,
          });
        }
      } catch {
        // Topic not present / not authorized from this host — skip quietly.
      }
    }
  }
}
