/**
 * KoreNet KoreID MCP — read-only visibility into the sovereign identity registry.
 *
 * Wraps the live koreid-platform API with a strictly non-mutating tool surface:
 * DID resolution, identity lookup/list, immutable audit trail, verifiable-
 * credential verification (idempotent, no registry mutation) and revocation
 * status. No identity registration, DID creation/deactivation, credential
 * issuance/revocation, KYC, proofing, or any other state-changing route is
 * exposed. Shadow-mode / fail-closed: on any upstream error the tool returns an
 * error envelope routed to korenet-infrastructure-errors and never fabricates.
 */
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { isInitializeRequest } from '@modelcontextprotocol/sdk/types.js';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';
import { createToolFailureResult } from './toolFailureResult.js';

type Session = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(entry: { correlationId: string; severity: Severity; message: string; data?: unknown }): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: 'mcp-koreid-server', ...entry }) + '\n');
}

const PRIMARY = (process.env['KOREID_API_PRIMARY_URL'] ?? 'http://koreid-platform.default.svc.cluster.local:80').replace(/\/+$/, '');
const FALLBACKS = (process.env['KOREID_API_FALLBACK_URLS'] ?? 'https://api.korenet.cloud')
  .split(',').map((v) => v.trim().replace(/\/+$/, '')).filter(Boolean);
const TOKEN = process.env['KOREID_API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';
const TIMEOUT_MS = Number(process.env['KOREID_HTTP_TIMEOUT_MS'] ?? '12000');

const IdentityInput = z.object({ aggregateId: z.string().min(1), correlationId: z.string().uuid().optional() });
const ListInput = z.object({ status: z.enum(['active', 'suspended', 'revoked', 'all']).default('all'), correlationId: z.string().uuid().optional() });
const DidInput = z.object({ did: z.string().min(1), correlationId: z.string().uuid().optional() });
const CredentialStatusInput = z.object({ credentialId: z.string().min(1), correlationId: z.string().uuid().optional() });
const VerifyInput = z.object({ credential: z.record(z.unknown()), correlationId: z.string().uuid().optional() });

function result(data: unknown, correlationId: string) {
  return { content: [{ type: 'text' as const, text: JSON.stringify({ ok: true, correlationId, data }, null, 2) }] };
}

function failure(tool: string, correlationId: string, details: unknown, error: unknown) {
  log({ correlationId, severity: 'HIGH', message: `${tool} unavailable`, data: details });
  return createToolFailureResult(tool, correlationId, { ok: false, tool, errorTopic: 'korenet-infrastructure-errors', details }, error);
}

async function requestJson(method: 'GET' | 'POST', path: string, correlationId: string, jsonBody?: unknown): Promise<{ base: string; status: number; body: unknown }> {
  const attempts: Array<{ base: string; status?: number; error?: string }> = [];
  for (const base of [PRIMARY, ...FALLBACKS]) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    try {
      const headers: Record<string, string> = { Accept: 'application/json', 'X-Correlation-Id': correlationId };
      if (TOKEN) headers.Authorization = `Bearer ${TOKEN}`;
      const init: RequestInit = { method, headers, signal: controller.signal };
      if (method === 'POST') { headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(jsonBody ?? {}); }
      const response = await fetch(`${base}${path}`, init);
      const text = await response.text();
      let body: unknown = text;
      try { body = text ? JSON.parse(text) : null; } catch { /* preserve exact source text */ }
      if (response.ok) return { base, status: response.status, body };
      attempts.push({ base, status: response.status, error: typeof body === 'string' ? body.slice(0, 300) : JSON.stringify(body).slice(0, 300) });
      // Auth/validation failures and explicit not-found are authoritative, not provider outages.
      if (response.status === 400 || response.status === 401 || response.status === 403 || response.status === 404) break;
    } catch (err) {
      attempts.push({ base, error: err instanceof Error ? err.message : String(err) });
    } finally {
      clearTimeout(timer);
    }
  }
  throw new Error(JSON.stringify({ method, path, attempts }));
}

function createMcpServer(): McpServer {
  const mcp = new McpServer({ name: 'mcp-koreid-server', version: '1.0.0' });
  const tool = mcp.tool.bind(mcp) as unknown as (name: string, description: string, schema: Record<string, unknown>, handler: (input: Record<string, unknown>) => Promise<unknown>) => void;

  tool('koreid_resolveDid', 'Resolve a KoreID decentralized identifier (DID) to its DID document. Read-only.', DidInput.shape, async (raw) => {
    const input = DidInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result(await requestJson('GET', `/api/v1/dids/resolve?did=${encodeURIComponent(input.did)}`, correlationId), correlationId); }
    catch (err) { return failure('koreid.resolveDid', correlationId, { did: input.did, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('koreid_getIdentity', 'Look up a sovereign identity aggregate by its aggregate id. Read-only.', IdentityInput.shape, async (raw) => {
    const input = IdentityInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result(await requestJson('GET', `/api/v1/identities/${encodeURIComponent(input.aggregateId)}`, correlationId), correlationId); }
    catch (err) { return failure('koreid.getIdentity', correlationId, { aggregateId: input.aggregateId, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('koreid_listIdentities', 'List registered sovereign identities, optionally filtered by status. Read-only.', ListInput.shape, async (raw) => {
    const input = ListInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    const query = input.status === 'all' ? '' : `?status=${encodeURIComponent(input.status)}`;
    try { return result(await requestJson('GET', `/api/v1/identities${query}`, correlationId), correlationId); }
    catch (err) { return failure('koreid.listIdentities', correlationId, { status: input.status, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('koreid_getIdentityAudit', 'Read the immutable audit trail for a sovereign identity aggregate. Read-only.', IdentityInput.shape, async (raw) => {
    const input = IdentityInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result(await requestJson('GET', `/api/v1/identities/${encodeURIComponent(input.aggregateId)}/audit`, correlationId), correlationId); }
    catch (err) { return failure('koreid.getIdentityAudit', correlationId, { aggregateId: input.aggregateId, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('koreid_getCredentialStatus', 'Get the revocation/validity status of an issued verifiable credential. Read-only.', CredentialStatusInput.shape, async (raw) => {
    const input = CredentialStatusInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result(await requestJson('GET', `/api/v1/credentials/${encodeURIComponent(input.credentialId)}/status`, correlationId), correlationId); }
    catch (err) { return failure('koreid.getCredentialStatus', correlationId, { credentialId: input.credentialId, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('koreid_verifyCredential', 'Verify a presented verifiable credential (signature, issuer, expiry, revocation). Idempotent verification only — does not mutate the registry.', VerifyInput.shape, async (raw) => {
    const input = VerifyInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result(await requestJson('POST', '/api/v1/credentials/verify', correlationId, input.credential), correlationId); }
    catch (err) { return failure('koreid.verifyCredential', correlationId, { reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('koreid_getHealth', 'Report KoreID MCP health, configured primary/fallbacks, and authentication posture.', {}, async () => {
    const correlationId = uuidv4();
    return result({ status: 'ok', service: 'mcp-koreid-server', primary: PRIMARY, fallbacks: FALLBACKS, bearerConfigured: Boolean(TOKEN), readOnly: true }, correlationId);
  });
  return mcp;
}

async function handleMcp(sessions: Map<string, Session>, req: Request, res: Response): Promise<void> {
  const sid = req.headers['mcp-session-id'] as string | undefined;
  let session = sid ? sessions.get(sid) : undefined;
  if (!session && !sid && req.method === 'POST' && isInitializeRequest(req.body)) {
    const server = createMcpServer();
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id: string): void => { sessions.set(id, { server, transport }); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    await server.connect(transport); session = { server, transport };
  } else if (!session) {
    res.status(sid ? 404 : 400).json({ jsonrpc: '2.0', error: { code: -32000, message: sid ? 'Session not found' : 'Mcp-Session-Id required' }, id: null }); return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express(); const PORT = Number(process.env['HEALTH_PORT'] ?? '8080');
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'ok', service: 'mcp-koreid-server', timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => res.status(200).json({ status: 'ready', service: 'mcp-koreid-server' }));

async function main(): Promise<void> {
  if (process.env['MCP_HTTP_ENABLED'] === 'true') {
    app.use(express.json()); const sessions = new Map<string, Session>();
    app.all('/mcp', async (req, res, next) => { try { req.headers.accept = 'application/json, text/event-stream'; await handleMcp(sessions, req, res); } catch (err) { next(err); } });
  } else { await createMcpServer().connect(new StdioServerTransport()); }
  app.listen(PORT, () => log({ correlationId: 'startup', severity: 'LOW', message: `listening on :${PORT}` }));
  log({ correlationId: 'startup', severity: 'LOW', message: 'started (read-only identity registry, failover-enabled)' });
}
main().catch((err) => { log({ correlationId: 'startup', severity: 'CRITICAL', message: err instanceof Error ? err.message : String(err) }); process.exit(1); });
