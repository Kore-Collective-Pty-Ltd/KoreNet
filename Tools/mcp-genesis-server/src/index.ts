/**
 * KoreNet MCP Genesis Server — Genesis Block 07 canonical truth anchoring.
 *
 * Maintains an append-only SHA-256 hash chain that anchors the provenance and
 * integrity of fleet knowledge: memory roots, snapshots, decisions, and
 * arbitrary knowledge subjects. Any downstream tampering is detectable by
 * re-walking the chain (truth validation network, #98).
 *
 * This is a KNOWLEDGE/TRUST chain, NOT a value ledger. It performs NO financial
 * execution and transfers no value. It is the canonical-memory root (#92,#99)
 * the rest of the Sovereign Intelligence program pins truth against.
 *
 * GOVERNANCE (MACHINE LAW): fail-closed, visible, auditable, no silent
 * execution. Every anchor/snapshot is itself the audit record (append-only,
 * never updated or deleted) and emits an event carrying correlationId /
 * causationId / timestampUtc / eventType. Chain appends are serialized with a
 * transaction advisory lock so heights and prev-hashes are strictly ordered.
 *
 * Auth: Microsoft Entra Workload Identity (DefaultAzureCredential) or an
 * explicit connection string. No embedded passwords.
 */

import { createHash } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { Pool } from 'pg';
import type { PoolClient, PoolConfig, QueryResultRow } from 'pg';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-genesis-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const GENESIS_EVENT_TOPIC = process.env['GENESIS_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const PG_CONNECTION_STRING =
  process.env['GENESIS_PG_CONNECTION_STRING'] ??
  process.env['POSTGRES_CONNECTION_STRING'] ??
  process.env['PG_CONNECTION_STRING'] ??
  process.env['DATABASE_URL'];
const PG_HOST = process.env['PGHOST'];
const PG_PORT = parseInt(process.env['PGPORT'] ?? '5432', 10);
const PG_DATABASE = process.env['PGDATABASE'];
const PG_USER = process.env['PGUSER'];
const PG_AAD_SCOPE = process.env['POSTGRES_AAD_SCOPE'] ?? 'https://ossrdbms-aad.database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['GENESIS_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['GENESIS_POOL_MAX'] ?? '5', 10);

const SCHEMA = process.env['GENESIS_SCHEMA'] ?? 'genesis_block';
// Advisory-lock key that serializes all chain appends across connections.
const CHAIN_LOCK_KEY = parseInt(process.env['GENESIS_CHAIN_LOCK_KEY'] ?? '70707', 10);

const ANCHOR_TYPES = ['knowledge', 'memory-root', 'snapshot', 'decision', 'provenance'] as const;
const HARD_MAX_ROWS = 1000;

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function sha256(input: string): string {
  return createHash('sha256').update(input, 'utf8').digest('hex');
}

/** Canonical anchor content hash. MUST match the SQL genesis seed formula. */
function anchorContentHash(height: number | bigint, type: string, subject: string, payloadHash: string, prevHash: string): string {
  return sha256(`${height}|${type}|${subject}|${payloadHash}|${prevHash}`);
}

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n'
  );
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

async function publishGenesisEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; anchorId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !GENESIS_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(GENESIS_EVENT_TOPIC);
  try {
    await sender.sendMessages({
      body: {
        eventType: evt.eventType,
        correlationId: evt.correlationId,
        causationId: evt.causationId ?? evt.correlationId,
        timestampUtc: new Date().toISOString(),
        source: SERVICE_NAME,
        agentId: evt.agentId,
        anchorId: evt.anchorId,
        detail: evt.detail ?? {},
      },
      contentType: 'application/json',
      correlationId: evt.correlationId,
      applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME, agentId: evt.agentId },
    });
  } catch (err: unknown) {
    await routeError(evt.correlationId, 'GENESIS_EVENT_PUBLISH_FAILED', `genesis event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType, anchorId: evt.anchorId });
  } finally {
    await sender.close();
  }
}

// ---------------------------------------------------------------------------
// PostgreSQL connectivity
// ---------------------------------------------------------------------------

let pool: Pool | undefined;

function poolConfigured(): boolean {
  return Boolean(PG_CONNECTION_STRING || (PG_HOST && PG_DATABASE && PG_USER));
}

async function getPool(): Promise<Pool> {
  if (pool) return pool;
  if (!poolConfigured()) {
    throw new Error('Genesis PostgreSQL is not configured: set GENESIS_PG_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING), or PGHOST/PGDATABASE/PGUSER for Workload Identity');
  }
  const base: PoolConfig = { max: POOL_MAX, statement_timeout: STATEMENT_TIMEOUT_MS, idle_in_transaction_session_timeout: STATEMENT_TIMEOUT_MS, application_name: SERVICE_NAME };
  if (PG_CONNECTION_STRING) {
    pool = new Pool({ ...base, connectionString: PG_CONNECTION_STRING });
  } else {
    pool = new Pool({
      ...base, host: PG_HOST, port: PG_PORT, database: PG_DATABASE, user: PG_USER, ssl: { rejectUnauthorized: true },
      password: async (): Promise<string> => {
        const token = await credential.getToken(PG_AAD_SCOPE);
        if (!token?.token) throw new Error(`Failed to acquire Entra token for scope ${PG_AAD_SCOPE}`);
        return token.token;
      },
    });
  }
  pool.on('error', (err: Error) => { void routeError(uuidv4(), 'GENESIS_POOL_ERROR', `Idle client error: ${err.message}`); });
  return pool;
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}': must match ${IDENTIFIER.source}`);
  if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`);
  return value;
}
const S = assertIdentifier('schema', SCHEMA);
const ANCHORS = `"${S}"."anchors"`;
const SNAPSHOTS = `"${S}"."snapshots"`;

async function runReadOnly<T extends QueryResultRow = QueryResultRow>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: PoolClient = await (await getPool()).connect();
  try {
    await client.query('BEGIN TRANSACTION READ ONLY');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sql, values: params });
    return { rows: result.rows, rowCount: result.rows.length };
  } finally {
    try { await client.query('ROLLBACK'); } catch { /* gone */ }
    client.release();
  }
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {};
  const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      for (const key of PG_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; }
      current = (current as { cause?: unknown }).cause;
    } else { parts.push(String(current)); current = undefined; }
    depth += 1;
  }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function gTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try {
    const data = await op();
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const { message, detail } = describeError(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail });
    return createToolFailureResult(tool, correlationId, { context, detail }, err);
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- genesis_anchor: append a truth anchor to the chain (WRITE, immutable) --
  tool(
    'genesis_anchor',
    'Append a canonical truth anchor to the Genesis Block 07 hash chain. Hashes the payload, chains the previous anchor, and returns the new block. Serialized + append-only + immutable. No value transfer. WRITE.',
    {
      anchorType: z.enum(ANCHOR_TYPES),
      subjectRef: z.string().min(1).max(512),
      payload: z.record(z.unknown()).default({}),
      agentId: z.string().min(1).max(128),
      metadata: z.record(z.unknown()).default({}),
      correlationId: z.string().uuid().optional(),
      causationId: z.string().optional(),
    },
    async (args: { anchorType: (typeof ANCHOR_TYPES)[number]; subjectRef: string; payload: Record<string, unknown>; agentId: string; metadata: Record<string, unknown>; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return gTool('genesis_anchor', corrId, async () => {
        const payloadHash = sha256(JSON.stringify(args.payload));
        const client: PoolClient = await (await getPool()).connect();
        try {
          await client.query('BEGIN');
          await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
          // Serialize appends: block until we hold the chain lock for this txn.
          await client.query('SELECT pg_advisory_xact_lock($1)', [CHAIN_LOCK_KEY]);
          const head = await client.query<{ block_height: string; content_hash: string }>(
            `SELECT block_height, content_hash FROM ${ANCHORS} ORDER BY block_height DESC LIMIT 1`
          );
          if (head.rowCount === 0) throw new Error('Genesis chain is not seeded — run sql/schema.sql first (fail-closed)');
          const prevHeight = BigInt(head.rows[0]!.block_height);
          const prevHash = head.rows[0]!.content_hash;
          const height = prevHeight + 1n;
          const contentHash = anchorContentHash(height, args.anchorType, args.subjectRef, payloadHash, prevHash);
          const ins = await client.query(
            `INSERT INTO ${ANCHORS}
               (block_height, anchor_type, subject_ref, payload_hash, prev_hash, content_hash, agent_id, correlation_id, causation_id, metadata)
             VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb)
             RETURNING anchor_id, block_height, anchor_type, subject_ref, payload_hash, prev_hash, content_hash, agent_id, correlation_id, causation_id, metadata, created_at`,
            [height.toString(), args.anchorType, args.subjectRef, payloadHash, prevHash, contentHash, args.agentId, corrId, args.causationId ?? corrId, JSON.stringify(args.metadata)]
          );
          await client.query('COMMIT');
          const anchor = ins.rows[0]!;
          await publishGenesisEvent({ eventType: 'GENESIS_ANCHORED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, anchorId: String(anchor['anchor_id']), detail: { anchorType: args.anchorType, blockHeight: anchor['block_height'], subjectRef: args.subjectRef } });
          return { correlationId: corrId, anchored: true, anchor };
        } catch (err) {
          try { await client.query('ROLLBACK'); } catch { /* gone */ }
          throw err;
        } finally {
          client.release();
        }
      }, { anchorType: args.anchorType, subjectRef: args.subjectRef, agentId: args.agentId });
    }
  );

  // -- genesis_verifyChain: re-walk + verify hashes (READ-ONLY, #98) ---------
  tool(
    'genesis_verifyChain',
    'Verify the integrity of the Genesis hash chain by recomputing every content_hash and checking prev_hash linkage from a starting height. Returns the first break if any. READ-ONLY.',
    { fromHeight: z.number().int().min(0).default(0), maxBlocks: z.number().int().min(1).max(100000).default(10000), correlationId: z.string().uuid().optional() },
    async ({ fromHeight, maxBlocks, correlationId }: { fromHeight: number; maxBlocks: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return gTool('genesis_verifyChain', corrId, async () => {
        const res = await runReadOnly<{ block_height: string; anchor_type: string; subject_ref: string; payload_hash: string; prev_hash: string; content_hash: string }>(
          `SELECT block_height, anchor_type, subject_ref, payload_hash, prev_hash, content_hash
           FROM ${ANCHORS} WHERE block_height >= $1 ORDER BY block_height ASC LIMIT $2`,
          [fromHeight, maxBlocks]
        );
        let prevHash: string | null = null;
        let verified = 0;
        for (const r of res.rows) {
          const recomputed = anchorContentHash(BigInt(r.block_height), r.anchor_type, r.subject_ref, r.payload_hash, r.prev_hash);
          if (recomputed !== r.content_hash) {
            return { correlationId: corrId, valid: false, verifiedBlocks: verified, break: { blockHeight: r.block_height, reason: 'content_hash mismatch', expected: recomputed, actual: r.content_hash } };
          }
          if (prevHash !== null && r.prev_hash !== prevHash) {
            return { correlationId: corrId, valid: false, verifiedBlocks: verified, break: { blockHeight: r.block_height, reason: 'prev_hash linkage broken', expected: prevHash, actual: r.prev_hash } };
          }
          prevHash = r.content_hash;
          verified += 1;
        }
        return { correlationId: corrId, valid: true, verifiedBlocks: verified, fromHeight };
      }, { fromHeight, maxBlocks });
    }
  );

  // -- genesis_getAnchor: fetch an anchor (READ-ONLY) ------------------------
  tool(
    'genesis_getAnchor',
    'Fetch a single anchor by anchor_id or block_height. READ-ONLY.',
    { anchorId: z.string().uuid().optional(), blockHeight: z.number().int().min(0).optional(), correlationId: z.string().uuid().optional() },
    async ({ anchorId, blockHeight, correlationId }: { anchorId?: string; blockHeight?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return gTool('genesis_getAnchor', corrId, async () => {
        if (!anchorId && blockHeight === undefined) throw new Error('Provide anchorId or blockHeight');
        const clause = anchorId ? 'anchor_id = $1' : 'block_height = $1';
        const val = anchorId ?? blockHeight;
        const res = await runReadOnly(`SELECT * FROM ${ANCHORS} WHERE ${clause} LIMIT 1`, [val]);
        return { correlationId: corrId, found: res.rowCount > 0, anchor: res.rows[0] ?? null };
      }, { anchorId, blockHeight });
    }
  );

  // -- genesis_listAnchors: browse the chain (READ-ONLY) ---------------------
  tool(
    'genesis_listAnchors',
    'List anchors, optionally filtered by anchorType or subjectRef, newest first. READ-ONLY.',
    { anchorType: z.enum([...ANCHOR_TYPES, 'genesis']).optional(), subjectRef: z.string().optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(50), correlationId: z.string().uuid().optional() },
    async ({ anchorType, subjectRef, limit, correlationId }: { anchorType?: string; subjectRef?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return gTool('genesis_listAnchors', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (anchorType) { params.push(anchorType); where.push(`anchor_type = $${params.length}`); }
        if (subjectRef) { params.push(subjectRef); where.push(`subject_ref = $${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(`SELECT * FROM ${ANCHORS} ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY block_height DESC LIMIT $${params.length}`, params);
        return { correlationId: corrId, anchors: res.rows, count: res.rowCount };
      }, { anchorType, subjectRef, limit });
    }
  );

  // -- genesis_snapshot: take a sovereign state snapshot (WRITE, #94) --------
  tool(
    'genesis_snapshot',
    'Take a sovereign state snapshot pinned to the current chain head. Hashes the state and records the head height/hash so the snapshot is provably positioned in history. WRITE.',
    { label: z.string().min(1).max(256), scope: z.string().min(1).max(128), state: z.record(z.unknown()).default({}), agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ label, scope, state, agentId, correlationId }: { label: string; scope: string; state: Record<string, unknown>; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return gTool('genesis_snapshot', corrId, async () => {
        const stateHash = sha256(JSON.stringify(state));
        const client: PoolClient = await (await getPool()).connect();
        try {
          await client.query('BEGIN');
          await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
          const head = await client.query<{ block_height: string; content_hash: string }>(`SELECT block_height, content_hash FROM ${ANCHORS} ORDER BY block_height DESC LIMIT 1`);
          if (head.rowCount === 0) throw new Error('Genesis chain is not seeded — run sql/schema.sql first (fail-closed)');
          const ins = await client.query(
            `INSERT INTO ${SNAPSHOTS} (label, scope, head_height, head_hash, state, state_hash, agent_id, correlation_id)
             VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7, $8)
             RETURNING snapshot_id, label, scope, head_height, head_hash, state_hash, agent_id, correlation_id, created_at`,
            [label, scope, head.rows[0]!.block_height, head.rows[0]!.content_hash, JSON.stringify(state), stateHash, agentId, corrId]
          );
          await client.query('COMMIT');
          const snap = ins.rows[0]!;
          await publishGenesisEvent({ eventType: 'GENESIS_SNAPSHOT', correlationId: corrId, agentId, anchorId: String(snap['snapshot_id']), detail: { label, scope, headHeight: snap['head_height'] } });
          return { correlationId: corrId, snapshot: snap };
        } catch (err) {
          try { await client.query('ROLLBACK'); } catch { /* gone */ }
          throw err;
        } finally {
          client.release();
        }
      }, { label, scope, agentId });
    }
  );

  // -- genesis_getProvenance: trace anchors for a subject (READ-ONLY, #95) ---
  tool(
    'genesis_getProvenance',
    'Return the full provenance trail (all chain anchors) for a subjectRef in chronological order. READ-ONLY.',
    { subjectRef: z.string().min(1).max(512), correlationId: z.string().uuid().optional() },
    async ({ subjectRef, correlationId }: { subjectRef: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return gTool('genesis_getProvenance', corrId, async () => {
        const res = await runReadOnly(`SELECT * FROM ${ANCHORS} WHERE subject_ref = $1 ORDER BY block_height ASC`, [subjectRef]);
        return { correlationId: corrId, subjectRef, trail: res.rows, count: res.rowCount };
      }, { subjectRef });
    }
  );

  // -- genesis_getRoot: the genesis anchor + chain head (READ-ONLY, #92) -----
  tool(
    'genesis_getRoot',
    'Return the genesis root anchor (block 0) and the current chain head (height + hash). READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return gTool('genesis_getRoot', corrId, async () => {
        const root = await runReadOnly(`SELECT * FROM ${ANCHORS} WHERE block_height = 0 LIMIT 1`, []);
        const head = await runReadOnly(`SELECT block_height, content_hash, created_at FROM ${ANCHORS} ORDER BY block_height DESC LIMIT 1`, []);
        const total = await runReadOnly(`SELECT COUNT(*)::bigint AS c FROM ${ANCHORS}`, []);
        return { correlationId: corrId, root: root.rows[0] ?? null, head: head.rows[0] ?? null, totalAnchors: total.rows[0]?.['c'] ?? '0' };
      });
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

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: Request, res: Response): Promise<void> {
  const candidateCorrelation = req.body?.params?.arguments?.correlationId ?? req.header('x-correlation-id');
  const parsedCorrelation = z.string().uuid().safeParse(candidateCorrelation);
  const correlationId = parsedCorrelation.success ? parsedCorrelation.data : uuidv4();
  const started = performance.now();
  let terminalLogged = false;
  res.setHeader('X-Correlation-Id', correlationId);
  res.once('finish', () => {
    if (terminalLogged) return;
    terminalLogged = true;
    log(correlationId, 'LOW', 'MCP_HTTP_RESPONSE_FINISHED', {
      method: req.method, statusCode: res.statusCode,
      durationMs: Math.round(performance.now() - started),
    });
  });
  res.once('close', () => {
    if (terminalLogged || res.writableFinished) return;
    terminalLogged = true;
    if (req.method === 'GET') {
      log(correlationId, 'LOW', 'MCP_HTTP_EVENT_STREAM_CLOSED', {
        method: req.method, statusCode: res.statusCode,
        durationMs: Math.round(performance.now() - started),
      });
      return;
    }
    void routeError(correlationId, 'MCP_HTTP_RESPONSE_INTERRUPTED',
      'MCP response closed before completion; operation outcome must be reconciled before retry', {
        method: req.method, statusCode: res.statusCode,
        durationMs: Math.round(performance.now() - started),
      });
  });
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;
  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => { sessions.set(newSessionId, { server, transport }); },
      onsessionclosed: (closedSessionId) => { sessions.delete(closedSessionId); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); }
    catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null }); return; }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null }); return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, postgresConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Genesis PostgreSQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  try { const p = await getPool(); await p.query('SELECT 1'); readyzCache = { ts: Date.now() }; return res.status(200).json({ status: 'ready', service: SERVICE_NAME }); }
  catch (err: unknown) { readyzCache = undefined; return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err) }); }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json({ limit: process.env['MCP_JSON_LIMIT'] ?? '4mb' }));
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(sessions, req, res); } catch (err: unknown) { next(err); } });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
