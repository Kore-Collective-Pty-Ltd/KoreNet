/**
 * KoreNet MCP LIFE OS Server — read-only observability over Genesis Block 07 LIFE.
 *
 * Exposes the LIFE sovereign OS (services/life-os, life-os.korenet.cloud) to the
 * agent fleet as READ-ONLY MCP tools: health, constitution, monetary-ledger
 * supply/balance/validation, ecosystem health, reputation, decision
 * explainability, revocation status and event count.
 *
 * GOVERNANCE (MACHINE LAW): observability only — NO financial execution. The
 * money-moving LIFE endpoints (mint/transfer/credit/staking/escrow/conditional/
 * treasury) are deliberately NOT exposed here; state-changing operations remain
 * gated behind the runbook executor (confirmation phrase + PNR preflight). Every
 * upstream call carries a correlationId; failures route to a Service Bus error
 * topic and fail closed.
 *
 * Auth: Microsoft Entra Workload Identity for Service Bus error routing (optional).
 * Upstream base URL from LIFE_OS_BASE_URL (in-cluster service or public host).
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { NextFunction, Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-life-os-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const LIFE_OS_BASE_URL = (
  process.env['LIFE_OS_BASE_URL'] ?? 'http://life-os.default.svc.cluster.local'
).replace(/\/+$/, '');
const UPSTREAM_TIMEOUT_MS = parseInt(process.env['LIFE_OS_TIMEOUT_MS'] ?? '15000', 10);

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential)
  : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: SERVICE_NAME,
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

async function routeError(
  correlationId: string,
  errorCode: string,
  message: string,
  context?: unknown
): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: {
        correlationId,
        severity: 'HIGH',
        source: SERVICE_NAME,
        timestamp: new Date().toISOString(),
        error: { code: errorCode, message, category: 'infrastructure' },
        context,
      },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', {
      errorCode,
      message: err instanceof Error ? err.message : String(err),
    });
  } finally {
    await sender.close();
  }
}

/** Read-only GET against the LIFE OS HTTP surface with a hard timeout. */
async function lifeGet(path: string, correlationId: string): Promise<unknown> {
  const url = `${LIFE_OS_BASE_URL}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), UPSTREAM_TIMEOUT_MS);
  try {
    const resp = await fetch(url, {
      method: 'GET',
      headers: { accept: 'application/json', 'x-correlation-id': correlationId },
      signal: controller.signal,
    });
    const text = await resp.text();
    let parsed: unknown;
    try {
      parsed = text ? JSON.parse(text) : null;
    } catch {
      parsed = { raw: text };
    }
    if (!resp.ok) {
      const err = new Error(`LIFE OS upstream ${resp.status} for ${path}`) as Error & {
        status?: number;
      };
      err.status = resp.status;
      throw err;
    }
    return parsed;
  } finally {
    clearTimeout(timer);
  }
}

async function pTool<T>(
  tool: string,
  correlationId: string,
  op: () => Promise<T>,
  context?: unknown
) {
  try {
    const data = await op();
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    await routeError(
      correlationId,
      `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`,
      `${tool} failed: ${err instanceof Error ? err.message : String(err)}`,
      { context }
    );
    return createToolFailureResult(tool, correlationId, { context: context ?? {} }, err);
  }
}

// ---------------------------------------------------------------------------
// MCP server — READ-ONLY LIFE observability tools
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  tool(
    'life_getHealth',
    'Get LIFE OS liveness: status, version, chain root, constitution id and validity. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('life_getHealth', corrId, async () => ({
        correlationId: corrId,
        health: await lifeGet('/healthz', corrId),
      }));
    }
  );

  tool(
    'life_getConstitution',
    'Get the anchored sovereign constitution (version, articles, monetary charter, ratifiers, KoreID). READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('life_getConstitution', corrId, async () => ({
        correlationId: corrId,
        constitution: await lifeGet('/api/v1/constitution', corrId),
      }));
    }
  );

  tool(
    'life_getLedgerSupply',
    'Get the LIFE monetary supply: unit, total supply and constitutional max supply. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('life_getLedgerSupply', corrId, async () => ({
        correlationId: corrId,
        supply: await lifeGet('/api/v1/ledger/supply', corrId),
      }));
    }
  );

  tool(
    'life_getLedgerBalance',
    'Get the LIFE ledger balance for a KoreID account. READ-ONLY.',
    { account: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ account, correlationId }: { account: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool(
        'life_getLedgerBalance',
        corrId,
        async () => ({
          correlationId: corrId,
          balance: await lifeGet(`/api/v1/ledger/balance/${encodeURIComponent(account)}`, corrId),
        }),
        { account }
      );
    }
  );

  tool(
    'life_validateLedger',
    'Validate the LIFE monetary ledger: re-derive the journal chain + confirm conservation of value. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('life_validateLedger', corrId, async () => ({
        correlationId: corrId,
        validation: await lifeGet('/api/v1/ledger/validate', corrId),
      }));
    }
  );

  tool(
    'life_getEcosystemHealth',
    'Get the composite ecosystem-health index (liquidity/participation/reconciliation/agents) with status band. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('life_getEcosystemHealth', corrId, async () => ({
        correlationId: corrId,
        ecosystem: await lifeGet('/api/v1/ecosystem/health', corrId),
      }));
    }
  );

  tool(
    'life_getReputation',
    'Get the multi-dimensional, time-decayed reputation score for a KoreID subject. READ-ONLY.',
    { subject: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ subject, correlationId }: { subject: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool(
        'life_getReputation',
        corrId,
        async () => ({
          correlationId: corrId,
          reputation: await lifeGet(`/api/v1/reputation/${encodeURIComponent(subject)}`, corrId),
        }),
        { subject }
      );
    }
  );

  tool(
    'life_explainDecision',
    'Get a human-readable explanation of a logged decision (actor, action, rationale, policies, challenges). READ-ONLY.',
    { decisionId: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ decisionId, correlationId }: { decisionId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool(
        'life_explainDecision',
        corrId,
        async () => ({
          correlationId: corrId,
          explanation: await lifeGet(
            `/api/v1/decisions/${encodeURIComponent(decisionId)}/explain`,
            corrId
          ),
        }),
        { decisionId }
      );
    }
  );

  tool(
    'life_getRevocationStatus',
    'Check whether a subject (KoreID/credential/key) is revoked in the LIFE revocation registry. READ-ONLY.',
    { subjectId: z.string().min(1).max(256), correlationId: z.string().uuid().optional() },
    async ({ subjectId, correlationId }: { subjectId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool(
        'life_getRevocationStatus',
        corrId,
        async () => ({
          correlationId: corrId,
          revocation: await lifeGet(
            `/api/v1/revocation/${encodeURIComponent(subjectId)}`,
            corrId
          ),
        }),
        { subjectId }
      );
    }
  );

  tool(
    'life_getEventCount',
    'Get the count of domain events emitted by the LIFE OS since start. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('life_getEventCount', corrId, async () => ({
        correlationId: corrId,
        events: await lifeGet('/api/v1/events/count', corrId),
      }));
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health
// ---------------------------------------------------------------------------

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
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
      res
        .status(404)
        .json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id) => {
        sessions.set(id, { server, transport });
      },
      onsessionclosed: (id) => {
        sessions.delete(id);
      },
    });
    transport.onclose = () => {
      if (transport.sessionId) sessions.delete(transport.sessionId);
    };
    session = { server, transport };
    try {
      await server.connect(transport);
    } catch {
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
      error: {
        code: -32000,
        message:
          'Bad Request: send an initialize request (POST with method "initialize") to start a ' +
          'session, or include the Mcp-Session-Id header from an established session.',
      },
      id: null,
    });
    return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) =>
  res.status(200).json({
    status: 'healthy',
    service: SERVICE_NAME,
    upstream: LIFE_OS_BASE_URL,
    timestamp: new Date().toISOString(),
  })
);

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  }
  try {
    await lifeGet('/healthz', uuidv4());
    readyzCache = { ts: Date.now() };
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
  } catch (err: unknown) {
    readyzCache = undefined;
    return res
      .status(503)
      .json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err) });
  }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json({ limit: process.env['MCP_JSON_LIMIT'] ?? '4mb' }));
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

  // Fail-closed JSON 404 for unknown routes (never leak an HTML error page).
  app.use((req: Request, res: Response) => {
    res.status(404).json({
      jsonrpc: '2.0',
      error: { code: -32601, message: `Not Found: ${req.method} ${req.path}` },
      id: null,
    });
  });

  // Structured JSON error handler. Without this, a thrown error falls through to
  // Express's default handler, which returns an HTML page with a stack trace
  // (violates KoreNet structured-logging doctrine + leaks internals). This routes
  // the failure to the error bus and returns a JSON-RPC error with a correlationId.
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  app.use((err: unknown, req: Request, res: Response, _next: NextFunction) => {
    const correlationId = req.header('x-correlation-id') ?? uuidv4();
    const message = err instanceof Error ? err.message : String(err);
    void routeError(correlationId, 'MCP_HTTP_UNHANDLED', `Unhandled MCP HTTP error: ${message}`, {
      method: req.method,
      path: req.path,
    });
    if (res.headersSent) return;
    res.status(500).json({
      jsonrpc: '2.0',
      error: { code: -32603, message: 'Internal error', correlationId },
      id: null,
    });
  });

  app.listen(PORT, () =>
    log(
      'startup',
      'LOW',
      `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}; upstream ${LIFE_OS_BASE_URL}`
    )
  );
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => {
  log(
    'startup',
    'CRITICAL',
    `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`
  );
  process.exit(1);
});
