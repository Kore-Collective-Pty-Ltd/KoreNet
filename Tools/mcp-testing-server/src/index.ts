/**
 * KoreNet MCP Testing Server
 *
 * A durable **test-run result store**: record a run, list/get runs, and summarise
 * pass/fail across recent runs. Test *execution* itself is done by the client's
 * existing hub tools (VS Code `runTests`, `devin`, `github` workflow dispatch) —
 * this server does not re-implement those; it is the canonical place their
 * results are recorded, queried, and rolled up.
 *
 * Filesystem-backed (TEST_RESULTS_ROOT) — no DB or secret dependencies, so it
 * starts clean and never crashloops. Writes are ordinary reversible JSON files.
 */

import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };

const SERVICE_NAME = 'mcp-testing-server';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const RESULTS_ROOT = path.resolve(process.env['TEST_RESULTS_ROOT'] ?? '.korenet/test-results');

const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, new DefaultAzureCredential())
  : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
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

async function tool<T>(name: string, correlationId: string, op: () => Promise<T>, context?: Record<string, unknown>) {
  try {
    const data = await op();
    log(correlationId, 'LOW', name, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${name.replace(/\./g, '_').toUpperCase()}_FAILED`, `${name} failed: ${message}`, context);
    return createToolFailureResult(name, correlationId, { context }, err);
  }
}

// --- Result store (filesystem, id-safe) ---------------------------------------

const RUN_ID_RE = /^[a-z0-9][a-z0-9-]{0,63}$/i;

function runFile(runId: string): string {
  if (!RUN_ID_RE.test(runId)) throw new Error(`invalid runId: ${runId}`);
  const p = path.resolve(RESULTS_ROOT, `${runId}.json`);
  const rel = path.relative(RESULTS_ROOT, p);
  if (rel.startsWith('..') || path.isAbsolute(rel)) throw new Error(`runId path escapes RESULTS_ROOT: ${runId}`);
  return p;
}

interface TestRun {
  runId: string;
  suite: string;
  status: 'PASS' | 'FAIL' | 'PARTIAL';
  passed: number;
  failed: number;
  skipped: number;
  durationMs: number;
  source: string;
  correlationId: string;
  recordedAt: string;
  details?: string;
}

async function readAllRuns(): Promise<TestRun[]> {
  let files: string[];
  try { files = await fs.readdir(RESULTS_ROOT); } catch { return []; }
  const runs: TestRun[] = [];
  for (const f of files) {
    if (!f.endsWith('.json')) continue;
    try { runs.push(JSON.parse(await fs.readFile(path.join(RESULTS_ROOT, f), 'utf-8')) as TestRun); } catch { /* skip corrupt */ }
  }
  runs.sort((a, b) => (b.recordedAt ?? '').localeCompare(a.recordedAt ?? ''));
  return runs;
}

// --- MCP server ----------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) { try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ } }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'test.recordRun',
    'Record a completed test run to the durable store. Write — reversible JSON file under TEST_RESULTS_ROOT.',
    {
      suite: z.string().min(1),
      status: z.enum(['PASS', 'FAIL', 'PARTIAL']),
      passed: z.number().int().min(0).default(0),
      failed: z.number().int().min(0).default(0),
      skipped: z.number().int().min(0).default(0),
      durationMs: z.number().int().min(0).default(0),
      source: z.string().default('unknown'),
      details: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (a: { suite: string; status: 'PASS' | 'FAIL' | 'PARTIAL'; passed: number; failed: number; skipped: number; durationMs: number; source: string; details?: string; correlationId?: string }) => {
      const corrId = a.correlationId ?? uuidv4();
      return tool('test.recordRun', corrId, async () => {
        await fs.mkdir(RESULTS_ROOT, { recursive: true });
        const runId = `${new Date().toISOString().replace(/[:.]/g, '-')}-${corrId.slice(0, 8)}`;
        const run: TestRun = { runId, suite: a.suite, status: a.status, passed: a.passed, failed: a.failed, skipped: a.skipped, durationMs: a.durationMs, source: a.source, correlationId: corrId, recordedAt: new Date().toISOString(), ...(a.details !== undefined ? { details: a.details } : {}) };
        await fs.writeFile(runFile(runId), JSON.stringify(run, null, 2), 'utf-8');
        return { correlationId: corrId, recorded: true, run };
      }, { suite: a.suite, status: a.status });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'test.listRuns',
    'List recent test runs (most recent first). Read-only.',
    { limit: z.number().int().min(1).max(200).default(25), suite: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ limit, suite, correlationId }: { limit: number; suite?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('test.listRuns', corrId, async () => {
        let runs = await readAllRuns();
        if (suite) runs = runs.filter((r) => r.suite === suite);
        return { correlationId: corrId, count: Math.min(runs.length, limit), runs: runs.slice(0, limit) };
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'test.getRun',
    'Get a single test run by runId. Read-only.',
    { runId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ runId, correlationId }: { runId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('test.getRun', corrId, async () => {
        const run = JSON.parse(await fs.readFile(runFile(runId), 'utf-8')) as TestRun;
        return { correlationId: corrId, run };
      }, { runId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'test.summary',
    'Aggregate pass/fail across recent runs (optionally filtered by suite). Read-only.',
    { limit: z.number().int().min(1).max(500).default(100), suite: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ limit, suite, correlationId }: { limit: number; suite?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('test.summary', corrId, async () => {
        let runs = await readAllRuns();
        if (suite) runs = runs.filter((r) => r.suite === suite);
        runs = runs.slice(0, limit);
        const agg = runs.reduce((acc, r) => { acc.passed += r.passed; acc.failed += r.failed; acc.skipped += r.skipped; acc.byStatus[r.status] = (acc.byStatus[r.status] ?? 0) + 1; return acc; }, { passed: 0, failed: 0, skipped: 0, byStatus: {} as Record<string, number> });
        const total = agg.passed + agg.failed + agg.skipped;
        return { correlationId: corrId, runs: runs.length, totals: agg, passRate: total > 0 ? Number(((agg.passed / total) * 100).toFixed(2)) : null };
      });
    }
  );

  return mcpServer;
}

// --- Transport + health --------------------------------------------------------

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, resultsRoot: RESULTS_ROOT, timestamp: new Date().toISOString() }));
app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  try {
    await fs.mkdir(RESULTS_ROOT, { recursive: true });
    await fs.access(RESULTS_ROOT);
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch (err: unknown) {
    return res.status(503).json({ status: 'not ready', reason: `RESULTS_ROOT unusable: ${err instanceof Error ? err.message : String(err)}`, correlationId });
  }
});

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: Request, res: Response): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;
  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id: string): void => { sessions.set(id, { server, transport }); },
      onsessionclosed: (id: string): void => { sessions.delete(id); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); } catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null }); return; }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(sessions, req, res); } catch (err: unknown) { next(err); } });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`, { resultsRoot: RESULTS_ROOT }));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
