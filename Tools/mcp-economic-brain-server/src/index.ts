/**
 * KoreNet MCP Economic Brain Server — shadow-mode monetary reasoning.
 *
 * The monetary intelligence layer (#81-#88). Records economic signals and
 * derives ADVISORY analyses over them: liquidity forecasting (#84), monetary
 * policy simulation (#85), capital optimization (#86) and corridor reasoning
 * (#81). All outputs are shadow-mode.
 *
 * GOVERNANCE (MACHINE LAW — SAFE REPLACEMENT PATTERN): this server performs NO
 * financial execution. It cannot move funds, settle, mint, burn, bridge, or
 * issue bank instructions — there is no such surface. Any input that requests
 * execution (e.g. `execute:true`) is BLOCKED (fail-closed): the attempt is
 * recorded to economic_brain.policy_violations, a policy-violation event is
 * routed, and only a shadow-mode analysis is returned.
 *
 * Monetary arithmetic is performed in Azure SQL `numeric` (exact) via
 * parameterized SELECTs — NEVER JavaScript floating point.
 *
 * Auth: Microsoft Entra Workload Identity or an explicit connection string.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import sql from 'mssql';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-economic-brain-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const COMPLIANCE_TOPIC = 'korenet-compliance-errors';
const ECON_EVENT_TOPIC = process.env['ECON_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SCHEMA = process.env['ECON_SCHEMA'] ?? 'economic_brain';

const SIGNAL_TYPES = ['liquidity', 'rate', 'fx', 'volume', 'exposure', 'settlement-latency', 'spread', 'balance'] as const;
const DAY_COUNT_BASES = { 'ACT/365': 365, 'ACT/360': 360, '30/360': 360 } as const;
const HARD_MAX_ROWS = 2000;

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown, topic = ERROR_TOPIC, category = 'infrastructure'): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(topic);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category }, context },
      contentType: 'application/json', correlationId, applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally { await sender.close(); }
}

async function publishEconEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !ECON_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(ECON_EVENT_TOPIC);
  try {
    await sender.sendMessages({
      body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, agentId: evt.agentId, shadowMode: true, detail: evt.detail ?? {} },
      contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME, agentId: evt.agentId },
    });
  } catch (err: unknown) {
    await routeError(evt.correlationId, 'ECON_EVENT_PUBLISH_FAILED', `econ event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType });
  } finally { await sender.close(); }
}

// ---------------------------------------------------------------------------
// Azure SQL connectivity (mssql + Entra workload identity)
// ---------------------------------------------------------------------------

const SQL_CONNECTION_STRING =
  process.env['ECON_SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER']; // e.g. korenet-sql-san-prod.database.windows.net
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_AAD_SCOPE = 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['ECON_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['ECON_POOL_MAX'] ?? '5', 10);

function poolConfigured(): boolean {
  return Boolean(SQL_CONNECTION_STRING || (SQL_SERVER && SQL_DATABASE));
}

function translateSql(text: string): string {
  // Legacy $n placeholders -> @pn; PG-only session/lock helpers mapped to T-SQL.
  let t = text;
  if (/^\s*BEGIN\s*$/.test(t) || /^\s*BEGIN\s+TRANSACTION/i.test(t)) return 'BEGIN_TRANSACTION_SENTINEL';
  if (/^\s*COMMIT\s*$/i.test(t)) return 'COMMIT_SENTINEL';
  if (/^\s*ROLLBACK\s*$/i.test(t)) return 'ROLLBACK_SENTINEL';
  if (/^\s*SELECT\s+set_config\(/i.test(t)) return 'NOOP_SENTINEL';
  t = t.replace(/\$(\d+)/g, '@p$1');
  return t;
}

interface CompatResult<T = Record<string, unknown>> { rows: T[]; rowCount: number }

async function runRequest(
  request: sql.Request,
  text: string,
  values: unknown[] | undefined,
): Promise<CompatResult> {
  const translated = translateSql(text);
  if (translated === 'NOOP_SENTINEL') return { rows: [], rowCount: 0 };
  values?.forEach((v, i) => {
    const name = `p${i + 1}`;
    if (typeof v === 'bigint') request.input(name, sql.BigInt, v.toString());
    else if (typeof v === 'number' && Number.isInteger(v)) request.input(name, sql.Int, v);
    else if (typeof v === 'number') request.input(name, sql.Float, v);
    else if (typeof v === 'boolean') request.input(name, sql.Bit, v);
    else if (v instanceof Date) request.input(name, sql.DateTime2, v);
    else if (v === null || v === undefined) request.input(name, sql.NVarChar(sql.MAX), null);
    else request.input(name, sql.NVarChar(sql.MAX), String(v));
  });
  const r = await request.query(translated);
  return { rows: r.recordset ?? [], rowCount: r.recordset?.length ?? r.rowsAffected?.[0] ?? 0 };
}

class CompatClient {
  private tx?: sql.Transaction;
  constructor(private readonly p: sql.ConnectionPool) {}
  async query<T = Record<string, unknown>>(arg: string | { text: string; values?: unknown[] }, values?: unknown[]): Promise<CompatResult<T>> {
    const text = typeof arg === 'string' ? arg : arg.text;
    const vals = typeof arg === 'string' ? values : arg.values;
    const translated = translateSql(text);
    if (translated === 'BEGIN_TRANSACTION_SENTINEL') {
      this.tx = new sql.Transaction(this.p);
      await this.tx.begin();
      return { rows: [], rowCount: 0 };
    }
    if (translated === 'COMMIT_SENTINEL') {
      try { await this.tx?.commit(); } finally { this.tx = undefined; }
      return { rows: [], rowCount: 0 };
    }
    if (translated === 'ROLLBACK_SENTINEL') {
      try { await this.tx?.rollback(); } finally { this.tx = undefined; }
      return { rows: [], rowCount: 0 };
    }
    if (translated === 'NOOP_SENTINEL') return { rows: [], rowCount: 0 };
    const request = this.tx ? new sql.Request(this.tx) : new sql.Request(this.p);
    return runRequest(request, text, vals) as Promise<CompatResult<T>>;
  }
  release(): void {
    if (this.tx) { void this.tx.rollback().catch(() => undefined); this.tx = undefined; }
  }
}

let pool: sql.ConnectionPool | undefined;

async function getPool(): Promise<sql.ConnectionPool> {
  if (pool) return pool;
  if (!poolConfigured()) {
    throw new Error('EconomicBrain Azure SQL is not configured: set ECON_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
  }
  let config: sql.config;
  if (SQL_CONNECTION_STRING) {
    const connEntries: Record<string, string> = Object.fromEntries(SQL_CONNECTION_STRING.split(';').filter((p: string) => p.includes('=')).map((p: string) => { const i = p.indexOf('='); return [p.slice(0, i).trim().toLowerCase(), p.slice(i + 1).trim()]; }));
    const connAuth = (connEntries['authentication'] ?? '').toLowerCase();
    if (!connAuth.includes('active directory')) {
      config = { connectionString: SQL_CONNECTION_STRING } as unknown as sql.config;
    } else {
      const sm = /^(?:tcp:)?([^,;]+?)(?:,(\d+))?\s*$/i.exec(connEntries['server'] ?? '');
      config = {
        server: sm?.[1] ?? '',
        port: sm?.[2] ? parseInt(sm[2], 10) : 1433,
        database: connEntries['database'] ?? '',
        options: { encrypt: true, trustServerCertificate: false },
        authentication: connAuth.includes('service principal')
          ? { type: 'azure-active-directory-service-principal-secret', options: { clientId: connEntries['user id'] ?? '', clientSecret: connEntries['password'] ?? '', tenantId: connEntries['tenant id'] ?? process.env['AZURE_TENANT_ID'] ?? '' } }
          : connAuth.includes('password')
            ? { type: 'azure-active-directory-password', options: { userName: connEntries['user id'] ?? '', password: connEntries['password'] ?? '', clientId: connEntries['client id'] ?? process.env['AZURE_CLIENT_ID'] ?? '04b07795-8ddb-461a-bbee-02f9e1bf7b46', tenantId: connEntries['tenant id'] ?? process.env['AZURE_TENANT_ID'] ?? '' } }
            : { type: 'azure-active-directory-default', options: {} },
      } as sql.config;
    }
  } else {
    const token = await credential.getToken(SQL_AAD_SCOPE);
    if (!token?.token) throw new Error(`Failed to acquire Entra token for scope ${SQL_AAD_SCOPE}`);
    config = {
      server: SQL_SERVER!, port: SQL_PORT, database: SQL_DATABASE!,
      options: { encrypt: true, trustServerCertificate: false },
      authentication: { type: 'azure-active-directory-access-token', options: { token: token.token } },
    };
  }
  const p = new sql.ConnectionPool({ ...config, pool: { max: POOL_MAX }, requestTimeout: STATEMENT_TIMEOUT_MS });
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'ECON_POOL_ERROR', `Pool error: ${err.message}`); });
  pool = await p.connect();
  return pool;
}

/** Pool-level parameterized query (pg pool.query(text, values) equivalent). */
async function poolQuery<T = Record<string, unknown>>(text: string, values?: unknown[]): Promise<CompatResult<T>> {
  const client = new CompatClient(await getPool());
  try { return await client.query<T>(text, values) as CompatResult<T>; } finally { client.release(); }
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`);
  if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`);
  return value;
}
const S = assertIdentifier('schema', SCHEMA);
const SIGNALS = `"${S}"."signals"`;
const ANALYSES = `"${S}"."analyses"`;
const VIOLATIONS = `"${S}"."policy_violations"`;

/** A monetary decimal string: digits with optional single decimal point and sign.
 * Parsed by Azure SQL numeric, never by JS Number — this guarantees exactness. */
const DECIMAL = /^-?\d{1,29}(\.\d{1,18})?$/;
function assertDecimal(kind: string, value: string): string {
  if (!DECIMAL.test(value)) throw new Error(`Invalid ${kind}: '${value}' must be an exact decimal string (max 29 int digits, 18 fractional), no float notation`);
  return value;
}

async function runReadOnly<T extends Record<string, unknown> = Record<string, unknown>>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: CompatClient = new CompatClient(await getPool());
  try {
    await client.query('BEGIN TRANSACTION READ ONLY');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sql, values: params });
    return { rows: result.rows, rowCount: result.rows.length };
  } finally { try { await client.query('ROLLBACK'); } catch { /* gone */ } client.release(); }
}

async function runWrite<T extends Record<string, unknown> = Record<string, unknown>>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: CompatClient = new CompatClient(await getPool());
  try {
    await client.query('BEGIN');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sql, values: params });
    await client.query('COMMIT');
    return { rows: result.rows, rowCount: result.rowCount ?? result.rows.length };
  } catch (err) { try { await client.query('ROLLBACK'); } catch { /* gone */ } throw err; }
  finally { client.release(); }
}

/**
 * Fail-closed execution guard (SAFE REPLACEMENT PATTERN). If a caller attempts
 * to drive execution, record the violation, route a compliance event, and throw.
 */
async function assertNoExecution(tool: string, correlationId: string, agentId: string, execute: boolean | undefined, detail: Record<string, unknown>): Promise<void> {
  if (!execute) return;
  await runWrite(`INSERT INTO ${VIOLATIONS} (attempted_tool, reason, detail, agent_id, correlation_id) VALUES ($1, $2, $3, $4, $5)`,
    [tool, 'financial execution is forbidden on the Economic Brain (shadow-mode only)', JSON.stringify(detail), agentId, correlationId]).catch(() => undefined);
  await routeError(correlationId, 'ECON_EXECUTION_BLOCKED', `Blocked execution attempt on ${tool} — shadow-mode only`, { tool, agentId, detail }, COMPLIANCE_TOPIC, 'compliance');
  await publishEconEvent({ eventType: 'ECON_POLICY_VIOLATION', correlationId, agentId, detail: { tool, ...detail } });
  throw new Error(`${tool}: execution is forbidden (fail-closed). This server produces shadow-mode analysis only.`);
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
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

async function eTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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

/** Confidence from sample size — a plain ratio (not money), so float is fine. */
function sampleConfidence(n: number): number {
  if (n <= 0) return 0;
  return Math.min(0.95, 0.3 + 0.65 * (1 - 1 / Math.sqrt(n)));
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- econ_recordSignal: store an economic observation (WRITE) --------------
  tool(
    'econ_recordSignal',
    'Record an economic signal (liquidity/rate/fx/volume/exposure/latency/spread/balance) as exact decimal into economic memory. Observation only — no execution. WRITE.',
    {
      signalType: z.enum(SIGNAL_TYPES),
      instrument: z.string().min(1).max(256),
      value: z.string().min(1).max(64),
      unit: z.string().max(32).default('unit'),
      confidence: z.number().min(0).max(1).default(0.5),
      source: z.string().max(128).default('unknown'),
      metadata: z.record(z.unknown()).default({}),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { signalType: (typeof SIGNAL_TYPES)[number]; instrument: string; value: string; unit: string; confidence: number; source: string; metadata: Record<string, unknown>; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return eTool('econ_recordSignal', corrId, async () => {
        const value = assertDecimal('value', args.value);
        const res = await runWrite(
          `INSERT INTO ${SIGNALS} (signal_type, instrument, value, unit, confidence, source, metadata, correlation_id)
           OUTPUT INSERTED.signal_id, INSERTED.signal_type, INSERTED.instrument, CONVERT(nvarchar(64), INSERTED.value) AS value, INSERTED.unit, INSERTED.confidence, INSERTED.source, INSERTED.observed_at
           VALUES ($1, $2, CAST($3 AS numeric(38,18)), $4, $5, $6, $7, $8)`,
          [args.signalType, args.instrument, value, args.unit, args.confidence, args.source, JSON.stringify(args.metadata), corrId]
        );
        return { correlationId: corrId, recorded: true, signal: res.rows[0] };
      }, { signalType: args.signalType, instrument: args.instrument });
    }
  );

  // -- econ_getSignals: query signals (READ-ONLY) ----------------------------
  tool(
    'econ_getSignals',
    'Query recorded economic signals by type / instrument, newest first. READ-ONLY.',
    { signalType: z.enum(SIGNAL_TYPES).optional(), instrument: z.string().optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(100), correlationId: z.string().uuid().optional() },
    async ({ signalType, instrument, limit, correlationId }: { signalType?: string; instrument?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return eTool('econ_getSignals', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (signalType) { params.push(signalType); where.push(`signal_type = $${params.length}`); }
        if (instrument) { params.push(instrument); where.push(`instrument = $${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(
          `SELECT signal_id, signal_type, instrument, CONVERT(nvarchar(64), value) AS value, unit, confidence, source, observed_at
           FROM ${SIGNALS} ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY observed_at DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`, params);
        return { correlationId: corrId, signals: res.rows, count: res.rowCount };
      }, { signalType, instrument, limit });
    }
  );

  // -- econ_analyzeLiquidity: exact liquidity forecast (READ + store) --------
  tool(
    'econ_analyzeLiquidity',
    'Shadow-mode liquidity forecast (#84) for an instrument. Uses the most recent N liquidity signals; computes exact mean/min/max and a naive next-period projection = last + mean_delta, all in Azure SQL numeric. Stores the analysis. No execution.',
    { instrument: z.string().min(1).max(256), window: z.number().int().min(2).max(HARD_MAX_ROWS).default(30), agentId: z.string().min(1).max(128), execute: z.boolean().optional(), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async (args: { instrument: string; window: number; agentId: string; execute?: boolean; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return eTool('econ_analyzeLiquidity', corrId, async () => {
        await assertNoExecution('econ_analyzeLiquidity', corrId, args.agentId, args.execute, { instrument: args.instrument });
        // Exact numeric aggregates over the recent window, ordered oldest->newest.
        const agg = await runReadOnly<{ n: string; mean: string | null; minv: string | null; maxv: string | null; first_v: string | null; last_v: string | null }>(
          `WITH recent AS (
             SELECT value, observed_at FROM ${SIGNALS}
             WHERE signal_type = 'liquidity' AND instrument = $1
             ORDER BY observed_at DESC OFFSET 0 ROWS FETCH NEXT $2 ROWS ONLY
           ), ordered AS (SELECT value, observed_at, row_number() OVER (ORDER BY observed_at ASC) AS rn FROM recent)
           SELECT CONVERT(nvarchar(32), COUNT(*)) AS n,
                  CONVERT(nvarchar(64), AVG(value)) AS mean,
                  CONVERT(nvarchar(64), MIN(value)) AS minv,
                  CONVERT(nvarchar(64), MAX(value)) AS maxv,
                  (SELECT CONVERT(nvarchar(64), value) FROM ordered ORDER BY rn ASC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY) AS first_v,
                  (SELECT CONVERT(nvarchar(64), value) FROM ordered ORDER BY rn DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY) AS last_v
           FROM ordered`,
          [args.instrument, args.window]
        );
        const row = agg.rows[0];
        const n = row ? parseInt(row.n, 10) : 0;
        if (n < 2) throw new Error(`Insufficient liquidity signals for '${args.instrument}': need >= 2, have ${n}`);
        // projection = last + (last - first)/(n-1)   — computed exactly in numeric.
        const proj = await runReadOnly<{ mean_delta: string; projection: string }>(
          `SELECT CONVERT(nvarchar(64), (CAST($1 AS numeric(38,18)) - CAST($2 AS numeric(38,18))) / CAST($3 AS numeric(38,18))) AS mean_delta,
                  CONVERT(nvarchar(64), CAST($4 AS numeric(38,18)) + (CAST($1 AS numeric(38,18)) - CAST($2 AS numeric(38,18))) / CAST($3 AS numeric(38,18))) AS projection`,
          [row!.last_v, row!.first_v, String(n - 1), row!.last_v]
        );
        const confidence = sampleConfidence(n);
        const result = { instrument: args.instrument, samples: n, mean: row!.mean, min: row!.minv, max: row!.maxv, first: row!.first_v, last: row!.last_v, meanDelta: proj.rows[0]!.mean_delta, nextPeriodProjection: proj.rows[0]!.projection, method: 'mean-delta-extrapolation', shadowMode: true };
        const stored = await runWrite(
          `INSERT INTO ${ANALYSES} (analysis_type, inputs, result, confidence, agent_id, correlation_id, causation_id)
           OUTPUT INSERTED.analysis_id, INSERTED.created_at
           VALUES ('liquidity-forecast', $1, $2, $3, $4, $5, $6)`,
          [JSON.stringify({ instrument: args.instrument, window: args.window }), JSON.stringify(result), confidence, args.agentId, corrId, args.causationId ?? corrId]
        );
        await publishEconEvent({ eventType: 'ECON_LIQUIDITY_FORECAST', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, detail: { instrument: args.instrument, samples: n } });
        return { correlationId: corrId, analysisId: stored.rows[0]?.['analysis_id'], confidence, result };
      }, { instrument: args.instrument, window: args.window });
    }
  );

  // -- econ_simulatePolicy: exact interest/policy simulation (compute+store) --
  tool(
    'econ_simulatePolicy',
    'Shadow-mode monetary policy simulation (#85): given a principal, annual rate %, days and day-count basis, computes exact simple interest and projected balance in Azure SQL numeric. Simulation only — no execution.',
    {
      principal: z.string().min(1).max(64),
      annualRatePct: z.string().min(1).max(32),
      days: z.number().int().min(0).max(36500),
      dayCountBasis: z.enum(['ACT/365', 'ACT/360', '30/360']).default('ACT/365'),
      agentId: z.string().min(1).max(128),
      execute: z.boolean().optional(),
      correlationId: z.string().uuid().optional(),
      causationId: z.string().optional(),
    },
    async (args: { principal: string; annualRatePct: string; days: number; dayCountBasis: keyof typeof DAY_COUNT_BASES; agentId: string; execute?: boolean; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return eTool('econ_simulatePolicy', corrId, async () => {
        await assertNoExecution('econ_simulatePolicy', corrId, args.agentId, args.execute, { principal: '***', days: args.days });
        const principal = assertDecimal('principal', args.principal);
        const rate = assertDecimal('annualRatePct', args.annualRatePct);
        const basis = DAY_COUNT_BASES[args.dayCountBasis];
        // interest = principal * (rate/100) * (days/basis)  — exact numeric.
        const calc = await runReadOnly<{ interest: string; projected: string }>(
          `SELECT CONVERT(nvarchar(64), CAST(CAST($1 AS numeric(38,18)) * (CAST($2 AS numeric(38,18)) / 100) * (CAST($3 AS numeric(38,18)) / CAST($4 AS numeric(38,18))) AS numeric(38,18))) AS interest,
                  CONVERT(nvarchar(64), CAST(CAST($1 AS numeric(38,18)) + CAST($1 AS numeric(38,18)) * (CAST($2 AS numeric(38,18)) / 100) * (CAST($3 AS numeric(38,18)) / CAST($4 AS numeric(38,18))) AS numeric(38,18))) AS projected`,
          [principal, rate, String(args.days), String(basis)]
        );
        const result = { principal, annualRatePct: rate, days: args.days, dayCountBasis: args.dayCountBasis, interest: calc.rows[0]!.interest, projectedBalance: calc.rows[0]!.projected, method: 'simple-interest', shadowMode: true };
        const stored = await runWrite(
          `INSERT INTO ${ANALYSES} (analysis_type, inputs, result, confidence, agent_id, correlation_id, causation_id)
           OUTPUT INSERTED.analysis_id
           VALUES ('policy-simulation', $1, $2, $3, $4, $5, $6)`,
          [JSON.stringify({ days: args.days, dayCountBasis: args.dayCountBasis }), JSON.stringify(result), 0.9, args.agentId, corrId, args.causationId ?? corrId]
        );
        await publishEconEvent({ eventType: 'ECON_POLICY_SIMULATION', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, detail: { days: args.days, basis: args.dayCountBasis } });
        return { correlationId: corrId, analysisId: stored.rows[0]?.['analysis_id'], result };
      }, { days: args.days, dayCountBasis: args.dayCountBasis });
    }
  );

  // -- econ_optimizeCapital: proportional allocation (compute+store, #86) ----
  tool(
    'econ_optimizeCapital',
    'Shadow-mode capital optimization (#86): allocate a total across weighted buckets proportionally to their weights, exact to the cent using Azure SQL numeric with a remainder-to-largest-bucket rounding rule. Advisory only — no execution.',
    {
      total: z.string().min(1).max(64),
      buckets: z.array(z.object({ name: z.string().min(1).max(128), weight: z.string().min(1).max(32) })).min(1).max(256),
      scale: z.number().int().min(0).max(18).default(2),
      agentId: z.string().min(1).max(128),
      execute: z.boolean().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { total: string; buckets: { name: string; weight: string }[]; scale: number; agentId: string; execute?: boolean; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return eTool('econ_optimizeCapital', corrId, async () => {
        await assertNoExecution('econ_optimizeCapital', corrId, args.agentId, args.execute, { buckets: args.buckets.length });
        const total = assertDecimal('total', args.total);
        for (const b of args.buckets) assertDecimal(`weight[${b.name}]`, b.weight);
        // Exact proportional split done in numeric; largest bucket absorbs the
        // rounding remainder so the parts sum exactly to total.
        const names = args.buckets.map((b) => b.name);
        const weights = args.buckets.map((b) => b.weight);
        const res = await runReadOnly<{ name: string; allocation: string }>(
          `WITH b AS (
             SELECT n.[value] AS name, CAST(w.[value] AS numeric(38,18)) AS weight, CAST(n.[key] AS int) AS idx
             FROM OPENJSON($1) AS n JOIN OPENJSON($2) AS w ON w.[key] = n.[key]
           ), t AS (SELECT SUM(weight) AS wsum FROM b),
           raw AS (
             SELECT b.name, b.idx, b.weight,
                    ROUND(CAST($3 AS numeric(38,18)) * b.weight / NULLIF(t.wsum, 0), $4) AS alloc
             FROM b CROSS JOIN t
           ), fixed AS (
             SELECT name, idx, weight, alloc,
                    (CAST($3 AS numeric(38,18)) - SUM(alloc) OVER ()) AS remainder,
                    row_number() OVER (ORDER BY weight DESC, idx ASC) AS rk
             FROM raw
           )
           SELECT name, CONVERT(nvarchar(64), CASE WHEN rk = 1 THEN alloc + remainder ELSE alloc END) AS allocation
           FROM fixed ORDER BY idx`,
          [JSON.stringify(names), JSON.stringify(weights), total, args.scale]
        );
        const result = { total, scale: args.scale, allocations: res.rows, method: 'proportional-remainder-to-largest', shadowMode: true };
        const stored = await runWrite(
          `INSERT INTO ${ANALYSES} (analysis_type, inputs, result, confidence, agent_id, correlation_id)
           OUTPUT INSERTED.analysis_id
           VALUES ('capital-optimization', $1, $2, $3, $4, $5)`,
          [JSON.stringify({ buckets: args.buckets, scale: args.scale }), JSON.stringify(result), 0.85, args.agentId, corrId]
        );
        return { correlationId: corrId, analysisId: stored.rows[0]?.['analysis_id'], result };
      }, { buckets: args.buckets.length });
    }
  );

  // -- econ_reasonCorridor: aggregate reasoning (READ + store, #81) ----------
  tool(
    'econ_reasonCorridor',
    'Shadow-mode corridor reasoning (#81): aggregate all recent signal types for an instrument into a structured reasoning summary with a confidence score. Stores the analysis. No execution.',
    { instrument: z.string().min(1).max(256), window: z.number().int().min(1).max(HARD_MAX_ROWS).default(50), agentId: z.string().min(1).max(128), execute: z.boolean().optional(), correlationId: z.string().uuid().optional() },
    async (args: { instrument: string; window: number; agentId: string; execute?: boolean; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return eTool('econ_reasonCorridor', corrId, async () => {
        await assertNoExecution('econ_reasonCorridor', corrId, args.agentId, args.execute, { instrument: args.instrument });
        const res = await runReadOnly<{ signal_type: string; n: string; mean: string; latest: string }>(
          `WITH recent AS (
             SELECT signal_type, value, observed_at,
                    row_number() OVER (PARTITION BY signal_type ORDER BY observed_at DESC) AS rn
             FROM ${SIGNALS} WHERE instrument = $1
           )
           SELECT signal_type, CONVERT(nvarchar(32), COUNT(*)) AS n, CONVERT(nvarchar(64), AVG(value)) AS mean,
                  MAX(CASE WHEN rn = 1 THEN CONVERT(nvarchar(64), value) END) AS latest
           FROM recent WHERE rn <= $2 GROUP BY signal_type ORDER BY signal_type`,
          [args.instrument, args.window]
        );
        const totalSamples = res.rows.reduce((acc, r) => acc + parseInt(r.n, 10), 0);
        const confidence = sampleConfidence(totalSamples);
        const result = { instrument: args.instrument, dimensions: res.rows, dimensionCount: res.rowCount, totalSamples, shadowMode: true };
        const stored = await runWrite(
          `INSERT INTO ${ANALYSES} (analysis_type, inputs, result, confidence, agent_id, correlation_id)
           OUTPUT INSERTED.analysis_id
           VALUES ('corridor-reasoning', $1, $2, $3, $4, $5)`,
          [JSON.stringify({ instrument: args.instrument, window: args.window }), JSON.stringify(result), confidence, args.agentId, corrId]
        );
        return { correlationId: corrId, analysisId: stored.rows[0]?.['analysis_id'], confidence, result };
      }, { instrument: args.instrument });
    }
  );

  // -- econ_getAnalyses: browse stored analyses (READ-ONLY) ------------------
  tool(
    'econ_getAnalyses',
    'List stored shadow-mode analyses by type, newest first. READ-ONLY.',
    { analysisType: z.enum(['liquidity-forecast', 'policy-simulation', 'capital-optimization', 'corridor-reasoning']).optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(50), correlationId: z.string().uuid().optional() },
    async ({ analysisType, limit, correlationId }: { analysisType?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return eTool('econ_getAnalyses', corrId, async () => {
        const params: unknown[] = []; let where = '';
        if (analysisType) { params.push(analysisType); where = `WHERE analysis_type = $${params.length}`; }
        params.push(limit);
        const res = await runReadOnly(`SELECT analysis_id, analysis_type, inputs, result, confidence, shadow_mode, agent_id, correlation_id, created_at FROM ${ANALYSES} ${where} ORDER BY created_at DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`, params);
        return { correlationId: corrId, analyses: res.rows, count: res.rowCount };
      }, { analysisType, limit });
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
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;
  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id) => { sessions.set(id, { server, transport }); },
      onsessionclosed: (id) => { sessions.delete(id); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); }
    catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null }); return; }
  } else { res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null }); return; }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), shadowMode: true, timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Economic Brain Azure SQL connection not configured' });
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
  log('startup', 'LOW', `${SERVICE_NAME} started (shadow-mode only)`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
