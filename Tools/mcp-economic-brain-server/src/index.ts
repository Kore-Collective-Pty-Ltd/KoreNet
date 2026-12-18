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
 * Monetary values are stored as exact DECIMAL(38,18) in Azure SQL and always
 * read back as NVARCHAR strings (never JS numbers). Monetary arithmetic
 * reproduces PostgreSQL `numeric` semantics exactly with scaled BigInt
 * (pgNumeric.ts / econMath.ts) — NEVER JavaScript floating point.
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
import { normalizeRow, resolveSqlConfig, sqlConfigured, withReadOnly, withTransaction, SQL_ERROR_FIELDS } from './sqlClient.js';
import type { SqlRow, SqlSettings } from './sqlClient.js';
import { canonical } from './pgNumeric.js';
import { allocateProportional, averageText, corridorDimension, liquidityProjection, simulateSimpleInterest } from './econMath.js';
import { createExecutionGuard } from './executionGuard.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-economic-brain-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const ECON_EVENT_TOPIC = process.env['ECON_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const STATEMENT_TIMEOUT_MS = parseInt(process.env['ECON_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['ECON_POOL_MAX'] ?? '5', 10);
const SQL_SETTINGS: SqlSettings = {
  connectionString:
    process.env['ECON_SQL_CONNECTION_STRING'] ??
    process.env['KORENET_SQL_CONNECTION_STRING'] ??
    process.env['SQL_CONNECTION_STRING'],
  server: process.env['SQL_SERVER'],
  port: parseInt(process.env['SQL_PORT'] ?? '1433', 10),
  database: process.env['SQL_DATABASE'],
  user: process.env['SQL_USER'],
  appName: SERVICE_NAME,
  requestTimeoutMs: STATEMENT_TIMEOUT_MS,
  poolMax: POOL_MAX,
  tenantId: process.env['AZURE_TENANT_ID'],
};
const SCHEMA = process.env['ECON_SCHEMA'] ?? 'economic_brain';
// Exact-match comparisons on text keys are case/accent sensitive, as in PostgreSQL.
const EXACT = 'COLLATE Latin1_General_100_BIN2';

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
// Azure SQL connectivity
// ---------------------------------------------------------------------------

let pool: sql.ConnectionPool | undefined;
function poolConfigured(): boolean { return sqlConfigured(SQL_SETTINGS); }

async function getPool(): Promise<sql.ConnectionPool> {
  if (pool) return pool;
  if (!poolConfigured()) throw new Error('Economic Brain Azure SQL is not configured: set ECON_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
  const p = new sql.ConnectionPool(resolveSqlConfig(SQL_SETTINGS));
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'ECON_POOL_ERROR', `Pool error: ${err.message}`); });
  pool = await p.connect();
  return pool;
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`);
  if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`);
  return value;
}
const S = assertIdentifier('schema', SCHEMA);
const SIGNALS = `[${S}].[signals]`;
const ANALYSES = `[${S}].[analyses]`;
const VIOLATIONS = `[${S}].[policy_violations]`;
// DECIMAL(38,18) is always returned as NVARCHAR text — never as a JS number.
const SIGNAL_COLUMNS = 'signal_id, signal_type, instrument, CAST(value AS NVARCHAR(64)) AS value, unit, confidence, source, observed_at';

/** A monetary decimal string: digits with optional single decimal point and sign.
 * Never parsed by JS Number — this guarantees exactness. */
const DECIMAL = /^-?\d{1,29}(\.\d{1,18})?$/;
function assertDecimal(kind: string, value: string): string {
  if (!DECIMAL.test(value)) throw new Error(`Invalid ${kind}: '${value}' must be an exact decimal string (max 29 int digits, 18 fractional), no float notation`);
  return value;
}

/** pg output shape: lowercase uuid text, parsed jsonb, canonical numeric text. */
function shapeSignal(row: SqlRow): SqlRow {
  const r = normalizeRow(row, { uuid: ['signal_id'], json: ['metadata'] });
  if (typeof r['value'] === 'string') r['value'] = canonical(r['value']);
  return r;
}
function shapeAnalysis(row: SqlRow): SqlRow {
  return normalizeRow(row, { uuid: ['analysis_id'], json: ['inputs', 'result'] });
}

async function runReadOnly<T extends SqlRow = SqlRow>(text: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  return withReadOnly(await getPool(), async (query) => {
    const result = await query<T>(text, params);
    return { rows: result.rows, rowCount: result.rows.length };
  });
}

async function runWrite<T extends SqlRow = SqlRow>(text: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  return withTransaction(await getPool(), async (query) => {
    const result = await query<T>(text, params);
    return { rows: result.rows, rowCount: result.rowsAffected || result.rows.length };
  });
}

/** INSERT an analysis row; returns { analysis_id, created_at } in the pg output shape. */
async function storeAnalysis(analysisType: string, inputs: unknown, result: unknown, confidence: number, agentId: string, correlationId: string, causationId: string | null): Promise<SqlRow | undefined> {
  const stored = await runWrite(
    `INSERT INTO ${ANALYSES} (analysis_type, inputs, result, confidence, agent_id, correlation_id, causation_id)
     OUTPUT INSERTED.analysis_id, INSERTED.created_at
     VALUES ($1, $2, $3, $4, $5, $6, $7)`,
    [analysisType, JSON.stringify(inputs), JSON.stringify(result), confidence, agentId, correlationId, causationId]
  );
  const row = stored.rows[0];
  return row ? shapeAnalysis(row) : undefined;
}

/**
 * Fail-closed execution guard (SAFE REPLACEMENT PATTERN). If a caller attempts
 * to drive execution, record the violation, route a compliance event, and throw.
 */
const assertNoExecution = createExecutionGuard({
  recordViolation: (tool, reason, detail, agentId, correlationId) =>
    runWrite(`INSERT INTO ${VIOLATIONS} (attempted_tool, reason, detail, agent_id, correlation_id) VALUES ($1, $2, $3, $4, $5)`,
      [tool, reason, JSON.stringify(detail), agentId, correlationId]),
  routeError: (correlationId, errorCode, message, context, topic, category) => routeError(correlationId, errorCode, message, context, topic, category),
  publishEvent: (evt) => publishEconEvent(evt),
});

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      for (const key of SQL_ERROR_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; }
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
          `DECLARE @ins TABLE (signal_id UNIQUEIDENTIFIER NOT NULL);
           INSERT INTO ${SIGNALS} (signal_type, instrument, value, unit, confidence, source, metadata, correlation_id)
           OUTPUT INSERTED.signal_id INTO @ins (signal_id)
           VALUES ($1, $2, CAST($3 AS DECIMAL(38,18)), $4, $5, $6, $7, $8);
           SELECT ${SIGNAL_COLUMNS} FROM ${SIGNALS} WHERE signal_id IN (SELECT signal_id FROM @ins);`,
          [args.signalType, args.instrument, value, args.unit, args.confidence, args.source, JSON.stringify(args.metadata), corrId]
        );
        return { correlationId: corrId, recorded: true, signal: res.rows[0] ? shapeSignal(res.rows[0]) : undefined };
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
        if (signalType) { params.push(signalType); where.push(`signal_type ${EXACT} = $${params.length}`); }
        if (instrument) { params.push(instrument); where.push(`instrument ${EXACT} = $${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(
          `SELECT TOP ($${params.length}) ${SIGNAL_COLUMNS}
           FROM ${SIGNALS} ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY observed_at DESC`, params);
        const signals = res.rows.map(shapeSignal);
        return { correlationId: corrId, signals, count: signals.length };
      }, { signalType, instrument, limit });
    }
  );

  // -- econ_analyzeLiquidity: exact liquidity forecast (READ + store) --------
  tool(
    'econ_analyzeLiquidity',
    'Shadow-mode liquidity forecast (#84) for an instrument. Uses the most recent N liquidity signals; computes exact mean/min/max and a naive next-period projection = last + mean_delta, all with exact PostgreSQL-numeric semantics (DECIMAL(38,18) storage, BigInt arithmetic). Stores the analysis. No execution.',
    { instrument: z.string().min(1).max(256), window: z.number().int().min(2).max(HARD_MAX_ROWS).default(30), agentId: z.string().min(1).max(128), execute: z.boolean().optional(), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async (args: { instrument: string; window: number; agentId: string; execute?: boolean; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return eTool('econ_analyzeLiquidity', corrId, async () => {
        await assertNoExecution('econ_analyzeLiquidity', corrId, args.agentId, args.execute, { instrument: args.instrument });
        // Exact aggregates over the recent window, ordered oldest->newest. DECIMAL is
        // returned as NVARCHAR; AVG is derived exactly from SUM/COUNT in-process.
        const agg = await runReadOnly<{ n: string; sum_v: string | null; minv: string | null; maxv: string | null; first_v: string | null; last_v: string | null }>(
          `WITH recent AS (
             SELECT TOP ($2) value, observed_at FROM ${SIGNALS}
             WHERE signal_type = N'liquidity' AND instrument ${EXACT} = $1
             ORDER BY observed_at DESC
           ), ordered AS (SELECT value, observed_at, ROW_NUMBER() OVER (ORDER BY observed_at ASC) AS rn FROM recent),
           agg AS (SELECT COUNT_BIG(*) AS n, SUM(value) AS sum_v, MIN(value) AS minv, MAX(value) AS maxv FROM ordered)
           SELECT CAST(agg.n AS NVARCHAR(20)) AS n,
                  CAST(agg.sum_v AS NVARCHAR(64)) AS sum_v,
                  CAST(agg.minv AS NVARCHAR(64)) AS minv,
                  CAST(agg.maxv AS NVARCHAR(64)) AS maxv,
                  (SELECT CAST(o.value AS NVARCHAR(64)) FROM ordered o WHERE o.rn = 1) AS first_v,
                  (SELECT CAST(o.value AS NVARCHAR(64)) FROM ordered o WHERE o.rn = agg.n) AS last_v
           FROM agg`,
          [args.instrument, args.window]
        );
        const row = agg.rows[0];
        const n = row ? parseInt(row.n, 10) : 0;
        if (n < 2) throw new Error(`Insufficient liquidity signals for '${args.instrument}': need >= 2, have ${n}`);
        if (row!.first_v === null || row!.last_v === null) throw new Error('Liquidity window first/last value unavailable (fail-closed)');
        // projection = last + (last - first)/(n-1)   — exact numeric semantics.
        const proj = liquidityProjection(row!.first_v, row!.last_v, n);
        const confidence = sampleConfidence(n);
        const result = { instrument: args.instrument, samples: n, mean: averageText(row!.sum_v, n), min: canonical(row!.minv), max: canonical(row!.maxv), first: canonical(row!.first_v), last: canonical(row!.last_v), meanDelta: proj.meanDelta, nextPeriodProjection: proj.projection, method: 'mean-delta-extrapolation', shadowMode: true };
        const stored = await storeAnalysis('liquidity-forecast', { instrument: args.instrument, window: args.window }, result, confidence, args.agentId, corrId, args.causationId ?? corrId);
        await publishEconEvent({ eventType: 'ECON_LIQUIDITY_FORECAST', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, detail: { instrument: args.instrument, samples: n } });
        return { correlationId: corrId, analysisId: stored?.['analysis_id'], confidence, result };
      }, { instrument: args.instrument, window: args.window });
    }
  );

  // -- econ_simulatePolicy: exact interest/policy simulation (compute+store) --
  tool(
    'econ_simulatePolicy',
    'Shadow-mode monetary policy simulation (#85): given a principal, annual rate %, days and day-count basis, computes exact simple interest and projected balance with exact PostgreSQL-numeric semantics (numeric(38,18) result). Simulation only — no execution.',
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
        // interest = principal * (rate/100) * (days/basis)  — exact numeric semantics, ::numeric(38,18).
        const calc = simulateSimpleInterest(principal, rate, args.days, basis);
        const result = { principal, annualRatePct: rate, days: args.days, dayCountBasis: args.dayCountBasis, interest: calc.interest, projectedBalance: calc.projected, method: 'simple-interest', shadowMode: true };
        const stored = await storeAnalysis('policy-simulation', { days: args.days, dayCountBasis: args.dayCountBasis }, result, 0.9, args.agentId, corrId, args.causationId ?? corrId);
        await publishEconEvent({ eventType: 'ECON_POLICY_SIMULATION', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, detail: { days: args.days, basis: args.dayCountBasis } });
        return { correlationId: corrId, analysisId: stored?.['analysis_id'], result };
      }, { days: args.days, dayCountBasis: args.dayCountBasis });
    }
  );

  // -- econ_optimizeCapital: proportional allocation (compute+store, #86) ----
  tool(
    'econ_optimizeCapital',
    'Shadow-mode capital optimization (#86): allocate a total across weighted buckets proportionally to their weights, exact to the cent with exact PostgreSQL-numeric semantics and a remainder-to-largest-bucket rounding rule. Advisory only — no execution.',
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
        // Exact proportional split with numeric semantics; largest bucket absorbs the
        // rounding remainder so the parts sum exactly to total.
        const allocations = allocateProportional(total, args.buckets, args.scale);
        const result = { total, scale: args.scale, allocations, method: 'proportional-remainder-to-largest', shadowMode: true };
        const stored = await storeAnalysis('capital-optimization', { buckets: args.buckets, scale: args.scale }, result, 0.85, args.agentId, corrId, null);
        return { correlationId: corrId, analysisId: stored?.['analysis_id'], result };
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
        const res = await runReadOnly<{ signal_type: string; n: string; sum_v: string | null; latest: string | null }>(
          `WITH recent AS (
             SELECT signal_type, value, observed_at,
                    ROW_NUMBER() OVER (PARTITION BY signal_type ORDER BY observed_at DESC) AS rn
             FROM ${SIGNALS} WHERE instrument ${EXACT} = $1
           )
           SELECT signal_type, CAST(COUNT_BIG(*) AS NVARCHAR(20)) AS n, CAST(SUM(value) AS NVARCHAR(64)) AS sum_v,
                  CAST(MAX(CASE WHEN rn = 1 THEN value END) AS NVARCHAR(64)) AS latest
           FROM recent WHERE rn <= $2 GROUP BY signal_type ORDER BY signal_type ${EXACT}`,
          [args.instrument, args.window]
        );
        const dimensions = res.rows.map(corridorDimension);
        const totalSamples = dimensions.reduce((acc, r) => acc + parseInt(r.n, 10), 0);
        const confidence = sampleConfidence(totalSamples);
        const result = { instrument: args.instrument, dimensions, dimensionCount: dimensions.length, totalSamples, shadowMode: true };
        const stored = await storeAnalysis('corridor-reasoning', { instrument: args.instrument, window: args.window }, result, confidence, args.agentId, corrId, null);
        return { correlationId: corrId, analysisId: stored?.['analysis_id'], confidence, result };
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
        if (analysisType) { params.push(analysisType); where = `WHERE analysis_type ${EXACT} = $${params.length}`; }
        params.push(limit);
        const res = await runReadOnly(`SELECT TOP ($${params.length}) analysis_id, analysis_type, inputs, result, confidence, shadow_mode, agent_id, correlation_id, created_at FROM ${ANALYSES} ${where} ORDER BY created_at DESC`, params);
        const analyses = res.rows.map(shapeAnalysis);
        return { correlationId: corrId, analyses, count: analyses.length };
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), postgresConfigured: poolConfigured(), shadowMode: true, timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Economic Brain Azure SQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  try { const p = await getPool(); await p.request().query('SELECT 1 AS ok'); readyzCache = { ts: Date.now() }; return res.status(200).json({ status: 'ready', service: SERVICE_NAME }); }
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
