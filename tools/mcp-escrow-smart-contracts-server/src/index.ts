/**
 * KoreNet MCP Escrow Smart Contracts Server
 *
 * Read-only escrow settlement and KoreChain anchoring observability.
 * No Ethereum RPC writes, contract deployment, escrow process, or ULL broadcast.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';


type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-escrow-smart-contracts-server';
const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? `${KORENET_API_BASE_URL}/.default`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-settlement-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'settlement' }, context },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

async function korenetGet(path: string, correlationId: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL env var is required');
  const tokenResponse = await credential.getToken(KORENET_API_SCOPE);
  if (!tokenResponse?.token) throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, {
    method: 'GET',
    headers: { Authorization: `Bearer ${tokenResponse.token}`, 'x-correlation-id': correlationId, Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`KoreNet API error ${response.status} for ${path}: ${await response.text()}`);
  return response.json() as Promise<unknown>;
}

/**
 * Build an MCP tool result that surfaces the ACTUAL underlying error to the
 * caller (isError result) instead of throwing. A thrown error is reported
 * opaquely as "cancelled" by the MCP client; an isError result carries the
 * real message, error name, wrapped cause (fetch/undici hide the real reason
 * in .cause) and a short stack so operators can see what actually failed.
 */
function toolFailure(tool: string, correlationId: string, err: unknown, context?: unknown) {
  const message = err instanceof Error ? err.message : String(err);
  const name = err instanceof Error ? err.name : 'Error';
  const cause = err instanceof Error && err.cause !== undefined
    ? (err.cause instanceof Error ? err.cause.message : String(err.cause))
    : undefined;
  const stack = err instanceof Error && err.stack
    ? err.stack.split('\n').slice(0, 6).join('\n')
    : undefined;
  return {
    isError: true as const,
    content: [{
      type: 'text' as const,
      text: JSON.stringify({
        success: false,
        error: `${tool} failed`,
        tool,
        correlationId,
        message,
        name,
        ...(cause !== undefined ? { cause } : {}),
        ...(context !== undefined ? { context } : {}),
        ...(stack ? { stack } : {}),
      }, null, 2),
    }],
  };
}

async function readTool(tool: string, path: string, correlationId: string, context?: unknown) {
  try {
    const data = await korenetGet(path, correlationId);
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
    return toolFailure(tool, correlationId, err, context);
  }
}


function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getContractStatus',
    'Read escrow smart contract settlement status and hashes. READ-ONLY.',
    { escrowId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ escrowId, correlationId }: { escrowId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.getContractStatus', `/api/escrow-db/settlement/status?escrowId=${encodeURIComponent(escrowId)}`, corrId, { escrowId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.listContractStatuses',
    'Read escrow smart contract settlement status page. READ-ONLY.',
    {
      page: z.number().int().min(0).default(0),
      pageSize: z.number().int().min(1).max(200).default(50),
      correlationId: z.string().uuid().optional(),
    },
    async ({ page, pageSize, correlationId }: { page: number; pageSize: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.listContractStatuses', `/api/escrow-db/settlement/status/all?page=${page}&pageSize=${pageSize}`, corrId, { page, pageSize });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getMetrics',
    'Read escrow service metrics. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.getMetrics', '/api/escrow-db/metrics', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getEscrow',
    'Read escrow record by escrowId. READ-ONLY.',
    { escrowId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ escrowId, correlationId }: { escrowId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.getEscrow', `/api/Escrow/${encodeURIComponent(escrowId)}`, corrId, { escrowId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getStats',
    'Read escrow aggregate stats. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.getStats', '/api/Escrow/stats', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getAuditTrail',
    'Read escrow audit trail by escrowId. READ-ONLY.',
    { escrowId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ escrowId, correlationId }: { escrowId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.getAuditTrail', `/api/Escrow/${encodeURIComponent(escrowId)}/audit-trail`, corrId, { escrowId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getSettlementPreview',
    'Read escrow settlement preview by escrowId. READ-ONLY.',
    { escrowId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ escrowId, correlationId }: { escrowId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.getSettlementPreview', `/api/Escrow/${encodeURIComponent(escrowId)}/settlement-preview`, corrId, { escrowId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.monitorSettlement',
    'Read escrow settlement monitor state by UETR. READ-ONLY.',
    { uetr: z.string().uuid('UETR must be a lowercase UUID with hyphens'), correlationId: z.string().uuid().optional() },
    async ({ uetr, correlationId }: { uetr: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('escrow.monitorSettlement', `/api/escrow/ops/settlement/monitor/${encodeURIComponent(uetr)}`, corrId, { uetr });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getRuntimeEndpoint',
    'Read escrow health/readiness/metrics endpoints. READ-ONLY.',
    { component: z.enum(['escrow', 'escrowStatus']), endpoint: z.enum(['health', 'readiness', 'metrics']), correlationId: z.string().uuid().optional() },
    async ({
      component,
      endpoint,
      correlationId,
    }: {
      component: 'escrow' | 'escrowStatus';
      endpoint: 'health' | 'readiness' | 'metrics';
      correlationId?: string;
    }) => {
      const corrId = correlationId ?? uuidv4();
      const paths = {
        escrow: {
          health: '/api/Escrow/health',
          readiness: '/api/Escrow/readiness',
          metrics: '/api/Escrow/metrics',
        },
        escrowStatus: {
          health: '/api/escrow-db/health',
          readiness: '/api/escrow-db/readiness',
          metrics: '/api/escrow-db/metrics',
        },
      };
      return readTool('escrow.getRuntimeEndpoint', paths[component][endpoint], corrId, { component, endpoint });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'escrow.getAnchoringPolicy',
    'Return escrow anchoring posture for agents: KoreChain preferred, no external Ethereum RPC writes.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const policy = {
        anchor: 'KoreChain',
        externalEthereumRpc: 'disabled',
        writeOperations: 'not exposed by this MCP server',
        failureMode: 'fail-closed',
        correlationId: corrId,
      };
      log(corrId, 'LOW', 'escrow.getAnchoringPolicy', policy);
      return { content: [{ type: 'text' as const, text: JSON.stringify(policy) }] };
    }
  );

  return mcpServer;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) {
    return body.some(isInitializeRequestBody);
  }
  if (body === null || typeof body !== 'object') {
    return false;
  }
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({
        jsonrpc: '2.0',
        error: { code: -32001, message: 'Session not found' },
        id: null,
      });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId) => {
        sessions.delete(closedSessionId);
      },
    });

    transport.onclose = () => {
      if (transport.sessionId) {
        sessions.delete(transport.sessionId);
      }
    };

    session = { server, transport };
    try {
      await server.connect(transport);
    } catch (connectErr: unknown) {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({
        jsonrpc: '2.0',
        error: { code: -32603, message: 'Internal error: transport connect failed' },
        id: null,
      });
      return;
    }
  } else {
    res.status(400).json({
      jsonrpc: '2.0',
      error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
      id: null,
    });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
  if (!KORENET_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'KORENET_API_BASE_URL not set' });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
