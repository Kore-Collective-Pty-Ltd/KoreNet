/**
 * KoreNet MCP Atomic Settlement Server
 *
 * Read-only atomic settlement observability plus gated runbook proposals.
 * It never calls FedNow/RippleNet/CBDC/atomic execution endpoints.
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

const SERVICE_NAME = 'mcp-atomic-settlement-server';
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
    'atomicSettlement.getMetrics',
    'Read atomic settlement service metrics and capabilities. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getMetrics', '/api/AtomicSettlement/metrics', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement.getCrossIntegrationStatus',
    'Read atomic settlement cross-integration status. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getCrossIntegrationStatus', '/api/AtomicSettlement/cross-integration/status', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement.getDocumentStatus',
    'Read generated atomic settlement document artifact by type. READ-ONLY.',
    {
      artifactType: z.enum(['settlement', 'batch', 'remediation']),
      artifactId: z.string().min(1),
      correlationId: z.string().uuid().optional(),
    },
    async ({ artifactType, artifactId, correlationId }: { artifactType: 'settlement' | 'batch' | 'remediation'; artifactId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getDocumentStatus', `/api/AtomicSettlement/documents/${artifactType}/${encodeURIComponent(artifactId)}`, corrId, { artifactType, artifactId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement.getRuntimeEndpoint',
    'Read atomic settlement health/readiness/cross-integration endpoints. READ-ONLY.',
    { endpoint: z.enum(['health', 'readiness', 'crossIntegrationStatus']), correlationId: z.string().uuid().optional() },
    async ({ endpoint, correlationId }: { endpoint: 'health' | 'readiness' | 'crossIntegrationStatus'; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const paths = {
        health: '/api/AtomicSettlement/health',
        readiness: '/api/AtomicSettlement/readiness',
        crossIntegrationStatus: '/api/AtomicSettlement/cross-integration/status',
      };
      return readTool('atomicSettlement.getRuntimeEndpoint', paths[endpoint], corrId, { endpoint });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement.getSwap',
    'Read atomic swap state by swapId from the v1 atomic module. READ-ONLY.',
    { swapId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ swapId, correlationId }: { swapId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getSwap', `/api/v1/atomic/swaps/${encodeURIComponent(swapId)}`, corrId, { swapId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement.getActiveSwaps',
    'Read active atomic swaps from the v1 atomic module. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getActiveSwaps', '/api/v1/atomic/swaps/active', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement.getAtomicModuleHealth',
    'Read v1 atomic module health. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getAtomicModuleHealth', '/api/v1/atomic/health', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement.proposeRunbook',
    'Return a gated atomic settlement runbook proposal. Does not execute anything.',
    {
      runbookId: z.enum(['RB-SETTLEMENT-RETRY-001', 'RB-RECONCILIATION-FORCE-001']),
      parameters: z.object({}).passthrough().default({}),
      correlationId: z.string().uuid().optional(),
    },
    async ({ runbookId, parameters, correlationId }: { runbookId: string; parameters: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const proposal = {
        runbookId,
        parameters,
        expectedOutcome: 'Atomic settlement remediation/retry is submitted only through runbook-mcp after human confirmation',
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
        executionTool: 'runbooks.execute',
        note: 'This atomic settlement MCP server does not expose settlement execution endpoints.',
        correlationId: corrId,
      };
      log(corrId, 'MEDIUM', 'atomicSettlement.proposeRunbook', proposal);
      return { content: [{ type: 'text' as const, text: JSON.stringify(proposal) }] };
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
