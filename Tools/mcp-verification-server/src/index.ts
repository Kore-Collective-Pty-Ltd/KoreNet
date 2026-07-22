/**
 * KoreNet MCP Verification Server
 *
 * Exposes the **KoreNet Verification Suite** over MCP as read-only tools. It does NOT
 * re-implement the probes — it reuses the single source of truth
 * `scripts/Invoke-KoreNetVerificationSuite.ps1` (avoid-duplication), shelling out with
 * `-Only <keys>` and returning the emitted RCPT receipt (continue-the-chain).
 *
 * Contract (matches GO-TIME operating rules):
 *   - READ-ONLY: the underlying script only does curl GET/HEAD, `kubectl get`, `az show/list`.
 *     No writes, deploys, runbooks, or fund movement. This server adds no new authority.
 *   - DISCOVERY-BEFORE-REQUEST / EVIDENCE-BEFORE-REPRESENTATION are enforced by the script.
 *   - Local stdio server (host has pwsh + kubectl + curl), mirroring skills-mcp / testing-mcp.
 */

import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { execFile } from 'node:child_process';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };

const SERVICE_NAME = 'mcp-verification-server';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const REPO_ROOT = path.resolve(process.env['VERIFY_REPO_ROOT'] ?? process.cwd());
const SCRIPT_PATH = path.join(REPO_ROOT, 'scripts', 'Invoke-KoreNetVerificationSuite.ps1');
const RECEIPT_DIR = path.join(REPO_ROOT, 'receipts');
const PWSH = process.env['VERIFY_PWSH'] ?? 'pwsh';
const RUN_TIMEOUT_MS = parseInt(process.env['VERIFY_TIMEOUT_MS'] ?? '180000', 10);

// Static registry (mirrors the priority-ordered $Tools in the PS script). Used for
// verify.listTools and to validate/allow-list -Only keys (no arbitrary arg injection).
const TOOL_REGISTRY: ReadonlyArray<{ key: string; tool: string; domain: string; priority: number }> = [
  { key: 'kcm1-health', tool: 'KCM1 Health', domain: 'KCM1', priority: 1 },
  { key: 'payroll-readiness', tool: 'Payroll Readiness', domain: 'Payroll', priority: 1 },
  { key: 'employee-record-checker', tool: 'Employee Record Checker', domain: 'Payroll', priority: 1 },
  { key: 'benefits-link-checker', tool: 'Benefits Link Checker', domain: 'Payroll', priority: 1 },
  { key: 'search-bar-visibility', tool: 'Search Bar Visibility', domain: 'Search', priority: 2 },
  { key: 'global-search-verify', tool: 'Global Search Verification', domain: 'Search', priority: 2 },
  { key: 'search-index-health', tool: 'Search Index Health', domain: 'Search', priority: 2 },
  { key: 'search-result-validator', tool: 'Search Result Validator', domain: 'Search', priority: 2 },
  { key: 'query-audit-logger', tool: 'Query Audit Logger', domain: 'Search', priority: 2 },
  { key: 'correlation-id-tracker', tool: 'Correlation ID Tracker', domain: 'Search', priority: 2 },
  { key: 'banking-site-validator', tool: 'Banking Site Validator', domain: 'Banking', priority: 3 },
  { key: 'fabric-workspace-health', tool: 'Fabric Workspace Health', domain: 'Fabric', priority: 4 },
  { key: 'pipeline-health', tool: 'Pipeline Health', domain: 'Fabric', priority: 4 },
  { key: 'dashboard-validator', tool: 'Dashboard Validator', domain: 'Fabric', priority: 4 },
  { key: 'fabric-integration', tool: 'Frontend/Backend Fabric Integration', domain: 'Fabric', priority: 4 },
  { key: 'treasury-file-count', tool: 'Treasury File Count', domain: 'Treasury', priority: 5 },
  { key: 'treasury-migration', tool: 'Treasury Migration Tracker', domain: 'Treasury', priority: 5 },
  { key: 'ncd-instrument-validator', tool: 'NCD Instrument Validator', domain: 'NCD', priority: 6 },
  { key: 'chain-continuity', tool: 'Chain Continuity Tool', domain: 'NCD', priority: 6 },
  { key: 'role-verification', tool: 'Role Verification', domain: 'Compliance', priority: 7 },
  { key: 'kyc-aml-status', tool: 'KYC/AML Status', domain: 'Compliance', priority: 7 },
  { key: 'privacy-checker', tool: 'Privacy Checker', domain: 'Compliance', priority: 7 },
  { key: 'agent-status-monitor', tool: 'Agent Status Monitor', domain: 'Agents', priority: 8 },
  { key: 'agent-evidence-collector', tool: 'Agent Evidence Collector', domain: 'Agents', priority: 8 },
  { key: 'agent-verification-reporter', tool: 'Agent Verification Reporter', domain: 'Agents', priority: 8 },
];
const VALID_KEYS = new Set(TOOL_REGISTRY.map((t) => t.key));
const RECEIPT_ID_RE = /^RCPT-KRN-\d{4}-VS\d{6,}$/;

const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, new DefaultAzureCredential())
  : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  // Diagnostics MUST go to stderr: in stdio transport mode stdout is the MCP
  // JSON-RPC channel, so writing logs there corrupts the protocol stream.
  process.stderr.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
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

// --- Suite runner (reuse the PS script; parse the emitted receipt) --------------

function runPwsh(args: string[]): Promise<{ stdout: string; stderr: string; code: number }> {
  return new Promise((resolve) => {
    execFile(PWSH, args, { cwd: REPO_ROOT, timeout: RUN_TIMEOUT_MS, maxBuffer: 16 * 1024 * 1024, windowsHide: true }, (err, stdout, stderr) => {
      const code = (err && typeof (err as { code?: unknown }).code === 'number') ? (err as { code: number }).code : (err ? 1 : 0);
      resolve({ stdout: stdout ?? '', stderr: stderr ?? '', code });
    });
  });
}

async function runSuite(only?: string[], query?: string, skipCluster?: boolean): Promise<unknown> {
  // validate keys against the allow-list (no arbitrary -Only injection)
  if (only && only.length) {
    const bad = only.filter((k) => !VALID_KEYS.has(k));
    if (bad.length) throw new Error(`unknown tool key(s): ${bad.join(', ')}. Use verify.listTools.`);
  }
  const args = ['-NoProfile', '-File', SCRIPT_PATH];
  if (only && only.length) { args.push('-Only', only.join(',')); }
  if (query) { args.push('-Query', query); }
  if (skipCluster) { args.push('-SkipCluster'); }

  const startTs = Date.now();
  const { stdout, stderr, code } = await runPwsh(args);

  // The script prints the receipt id; read that receipt (the authoritative evidence).
  const idMatch = stdout.match(/RCPT-KRN-\d{4}-VS\d{6,}/);
  if (idMatch) {
    const rid = idMatch[0];
    try {
      const raw = await fs.readFile(path.join(RECEIPT_DIR, `${rid}.json`), 'utf-8');
      return JSON.parse(raw);
    } catch { /* fall through to stdout summary */ }
  }
  if (code !== 0 && !idMatch) {
    throw new Error(`verification suite failed (exit ${code}): ${(stderr || stdout).slice(-500)}`);
  }
  return { note: 'receipt not located; returning raw output tail', exitCode: code, durationMs: Date.now() - startTs, outputTail: stdout.slice(-2000) };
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
    'verify.listTools',
    'List the available verification tools (key / tool / domain / priority). Read-only, static registry.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('verify.listTools', corrId, async () => ({ correlationId: corrId, count: TOOL_REGISTRY.length, tools: TOOL_REGISTRY }));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'verify.run',
    'Run the KoreNet Verification Suite (read-only) and return the RCPT receipt (evidence + statuses). Optionally scope with `only` tool keys, drive the search flow with `query`, or skip cluster discovery.',
    {
      only: z.array(z.string()).max(30).optional(),
      query: z.string().max(200).optional(),
      skipCluster: z.boolean().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (a: { only?: string[]; query?: string; skipCluster?: boolean; correlationId?: string }) => {
      const corrId = a.correlationId ?? uuidv4();
      return tool('verify.run', corrId, async () => {
        const receipt = await runSuite(a.only, a.query, a.skipCluster);
        return { correlationId: corrId, receipt };
      }, { only: a.only, query: a.query, skipCluster: a.skipCluster });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'verify.getReceipt',
    'Read a previously-emitted verification receipt by id (RCPT-KRN-YYYY-VS...). Read-only.',
    { receiptId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ receiptId, correlationId }: { receiptId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('verify.getReceipt', corrId, async () => {
        if (!RECEIPT_ID_RE.test(receiptId)) throw new Error(`invalid receiptId: ${receiptId}`);
        const raw = await fs.readFile(path.join(RECEIPT_DIR, `${receiptId}.json`), 'utf-8');
        return { correlationId: corrId, receipt: JSON.parse(raw) };
      }, { receiptId });
    }
  );

  return mcpServer;
}

// --- Transport + health --------------------------------------------------------

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, repoRoot: REPO_ROOT, scriptPath: SCRIPT_PATH, timestamp: new Date().toISOString() }));
app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  try {
    await fs.access(SCRIPT_PATH);
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch (err: unknown) {
    return res.status(503).json({ status: 'not ready', reason: `verification script not found at ${SCRIPT_PATH}: ${err instanceof Error ? err.message : String(err)}`, correlationId });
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
    // Only bind the HTTP/health port in HTTP mode. In stdio mode (how the hub
    // spawns this server) binding a fixed port crashes on EADDRINUSE and the
    // MCP handshake never completes -> zero tools exposed.
    app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT} (MCP HTTP at /mcp)`, { repoRoot: REPO_ROOT, scriptPath: SCRIPT_PATH }));
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
