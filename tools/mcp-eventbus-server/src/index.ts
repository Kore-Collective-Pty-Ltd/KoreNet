/**
 * KoreNet MCP Eventbus Server
 *
 * Exposes eventbus.publish tool for routing events/errors to Azure Service Bus topics.
 * Authentication: Workload Identity (DefaultAzureCredential) — no secrets in code.
 *
 * Error routing contract:
 *   payment-*     → korenet-payment-errors
 *   settlement-*  → korenet-settlement-errors
 *   compliance-*  → korenet-compliance-errors
 *   infra-*       → korenet-infrastructure-errors
 *   vault-*|auth-* → korenet-vault-errors
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';

// ---------------------------------------------------------------------------
// Structured logger (JSON, no console.log in production paths)
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

interface LogEntry {
  timestamp: string;
  source: string;
  correlationId: string;
  severity: Severity;
  message: string;
  data?: unknown;
}

function log(entry: Omit<LogEntry, 'timestamp' | 'source'>): void {
  const line: LogEntry = {
    timestamp: new Date().toISOString(),
    source: 'mcp-eventbus-server',
    ...entry,
  };
  process.stdout.write(JSON.stringify(line) + '\n');
}

// ---------------------------------------------------------------------------
// Configuration (from env — no hardcoded values)
// ---------------------------------------------------------------------------

const SB_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
if (!SB_NAMESPACE_FQDN) {
  log({ correlationId: 'startup', severity: 'CRITICAL', message: 'SERVICE_BUS_NAMESPACE_FQDN env var is required' });
  process.exit(1);
}

const KORENET_EVENT_TOPICS = [
  'quest-decision-log',
  'quest-campaign-events',
  'korenet-payment-errors',
  'korenet-settlement-errors',
  'korenet-compliance-errors',
  'korenet-infrastructure-errors',
  'korenet-vault-errors',
  'sentinel-events',
  // 2-way ingress topics (Slice B: Graph webhook, Slice C: GitHub webhook)
  'korenet-graph-events',
] as const;

const VALID_TOPICS = new Set<string>(KORENET_EVENT_TOPICS);

// ---------------------------------------------------------------------------
// Service Bus client (Workload Identity)
// ---------------------------------------------------------------------------

const credential = new DefaultAzureCredential();
const sbClient = new ServiceBusClient(SB_NAMESPACE_FQDN, credential);

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------

const server = new McpServer({
  name: 'mcp-eventbus-server',
  version: '1.0.0',
});

const PublishInputSchema = z.object({
  topic: z.enum(KORENET_EVENT_TOPICS),
  payload: z.object({}).passthrough().describe('Arbitrary JSON payload object to include in the event'),
  correlationId: z.string().uuid().optional(),
  causationId: z.string().uuid().optional(),
  severity: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']).default('MEDIUM'),
});

// eslint-disable-next-line @typescript-eslint/no-explicit-any
(server.tool as any)(
  'eventbus.publish',
  'Publish a structured event/error to the specified KoreNet Service Bus topic.',
  PublishInputSchema.shape,
  async (input: z.infer<typeof PublishInputSchema>) => {
    const correlationId = input.correlationId ?? uuidv4();
    const causationId = input.causationId ?? correlationId;
    if (!VALID_TOPICS.has(input.topic)) {
      throw new Error(
        `eventbus.publish rejected: topic '${input.topic}' is not in the KoreNet allowlist`
      );
    }
    const sender = sbClient.createSender(input.topic);

    const message = {
      correlationId,
      causationId,
      severity: input.severity,
      topic: input.topic,
      source: 'mcp-eventbus-server',
      timestamp: new Date().toISOString(),
      ...input.payload,
    };

    try {
      await sender.sendMessages({
        body: message,
        contentType: 'application/json',
        correlationId,
        applicationProperties: {
          correlationId,
          causationId,
          severity: input.severity,
          topic: input.topic,
          source: 'mcp-eventbus-server',
        },
      });

      log({
        correlationId,
        severity: input.severity,
        message: `Published to ${input.topic}`,
        data: { topic: input.topic },
      });

      return {
        content: [
          {
            type: 'text',
            text: JSON.stringify({
              success: true,
              correlationId,
              topic: input.topic,
              severity: input.severity,
              timestamp: message.timestamp,
            }),
          },
        ],
      };
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : String(err);
      log({
        correlationId,
        severity: 'CRITICAL',
        message: `Failed to publish to ${input.topic}: ${errorMessage}`,
      });
      // Surface error to caller — do not silence
      throw new Error(`eventbus.publish failed [topic=${input.topic}, correlationId=${correlationId}]: ${errorMessage}`);
    } finally {
      await sender.close();
    }
  }
);

// ---------------------------------------------------------------------------
// Health endpoint (for liveness/readiness probes)
// ---------------------------------------------------------------------------

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

app.get('/healthz', (_req, res) => {
  res.status(200).json({ status: 'ok', service: 'mcp-eventbus-server', timestamp: new Date().toISOString() });
});

app.get('/readyz', (_req, res) => {
  // Verify Service Bus client is configured
  if (!SB_NAMESPACE_FQDN) {
    return res.status(503).json({ status: 'not ready', reason: 'SERVICE_BUS_NAMESPACE_FQDN not set' });
  }
  return res.status(200).json({ status: 'ready', service: 'mcp-eventbus-server' });
});

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';

  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    app.post('/mcp', async (req, res) => {
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4() });
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
    });
    app.get('/mcp', async (req, res) => {
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4() });
      await server.connect(transport);
      await transport.handleRequest(req, res);
    });
    app.delete('/mcp', async (req, res) => {
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4() });
      await server.connect(transport);
      await transport.handleRequest(req, res);
    });
  } else {
    const transport = new StdioServerTransport();
    await server.connect(transport);
  }

  app.listen(PORT, () => {
    log({ correlationId: 'startup', severity: 'LOW', message: `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}` });
  });

  log({ correlationId: 'startup', severity: 'LOW', message: 'mcp-eventbus-server started' });
}

main().catch((err: unknown) => {
  log({
    correlationId: 'startup',
    severity: 'CRITICAL',
    message: `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`,
  });
  process.exit(1);
});
