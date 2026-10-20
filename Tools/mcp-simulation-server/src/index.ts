/**
 * KoreNet MCP Simulation Server — deterministic counterfactual / what-if engine.
 *
 * The reasoning-layer simulator (#37 counterfactual simulator, #35 autonomous
 * planning evaluation, #36 emergent reasoning via scenario composition). Defines
 * named scenarios (initial numeric state + ordered parameterized steps), runs
 * them with EXACT fixed-point arithmetic (see fixedpoint.ts — never IEEE-754),
 * stores runs for replay, and compares scenario outcomes.
 *
 * GOVERNANCE (MACHINE LAW): deterministic computation only — NO financial
 * execution. A simulation projects hypothetical numbers; it never moves value,
 * settles, or issues instructions. Scenarios + runs are persisted for
 * replay/audit and every run emits an event carrying correlationId/causationId/
 * timestampUtc/eventType. Fails closed on invalid input / unreachable DB.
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
import { runScenario, diffStates, OPS, DEFAULT_SCALE } from './fixedpoint.js';
import type { Step } from './fixedpoint.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-simulation-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const SIM_EVENT_TOPIC = process.env['SIM_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// ---------------------------------------------------------------------------
// Azure SQL connectivity (mssql + Entra workload identity)
// ---------------------------------------------------------------------------

const SQL_CONNECTION_STRING =
  process.env['SIM_SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER']; // e.g. korenet-sql-san-prod.database.windows.net
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_AAD_SCOPE = 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['SIM_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['SIM_POOL_MAX'] ?? '5', 10);
const SCHEMA = process.env['SIM_SCHEMA'] ?? 'sim_lab';
const HARD_MAX_ROWS = 1000;
const HARD_MAX_STEPS = 1000;

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try { await sender.sendMessages({ body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context }, contentType: 'application/json', correlationId, applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode } }); }
  catch (err: unknown) { log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) }); }
  finally { await sender.close(); }
}

async function publishSimEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !SIM_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(SIM_EVENT_TOPIC);
  try { await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, agentId: evt.agentId, shadowMode: true, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } }); }
  catch (err: unknown) { await routeError(evt.correlationId, 'SIM_EVENT_PUBLISH_FAILED', `sim event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
  finally { await sender.close(); }
}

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
    throw new Error('Simulation Azure SQL is not configured: set SIM_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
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
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'SIM_POOL_ERROR', `Pool error: ${err.message}`); });
  pool = await p.connect();
  return pool;
}

/** Pool-level parameterized query (pg pool.query(text, values) equivalent). */
async function poolQuery<T = Record<string, unknown>>(text: string, values?: unknown[]): Promise<CompatResult<T>> {
  const client = new CompatClient(await getPool());
  try { return await client.query<T>(text, values) as CompatResult<T>; } finally { client.release(); }
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string { if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`); if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`); return value; }
const S = assertIdentifier('schema', SCHEMA);
const SCENARIOS = `"${S}"."scenarios"`;
const RUNS = `"${S}"."runs"`;

async function runReadOnly<T extends Record<string, unknown> = Record<string, unknown>>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: CompatClient = new CompatClient(await getPool());
  try { await client.query('BEGIN TRANSACTION READ ONLY'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const result = await client.query<T>({ text: sql, values: params }); return { rows: result.rows, rowCount: result.rows.length }; }
  finally { try { await client.query('ROLLBACK'); } catch { /* gone */ } client.release(); }
}

async function withTxn<T>(fn: (client: CompatClient) => Promise<T>): Promise<T> {
  const client: CompatClient = new CompatClient(await getPool());
  try { await client.query('BEGIN'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const r = await fn(client); await client.query('COMMIT'); return r; }
  catch (err) { try { await client.query('ROLLBACK'); } catch { /* gone */ } throw err; }
  finally { client.release(); }
}

/** Former jsonb columns are NVARCHAR(MAX) under Azure SQL — parse on read to preserve pg semantics. */
function parseJsonColumn<T>(v: unknown): T {
  return (typeof v === 'string' ? JSON.parse(v) : v) as T;
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) { if (current instanceof Error) { if (current.message) parts.push(current.message); for (const key of PG_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; } current = (current as { cause?: unknown }).cause; } else { parts.push(String(current)); current = undefined; } depth += 1; }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function simTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try { const data = await op(); log(correlationId, 'LOW', tool, context); return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] }; }
  catch (err: unknown) { const { message, detail } = describeError(err); await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail }); return createToolFailureResult(tool, correlationId, { context, detail }, err); }
}

// zod schemas for scenario definition
const stepSchema = z.object({
  op: z.enum(OPS as unknown as [string, ...string[]]),
  var: z.string().min(1).max(64),
  value: z.string().max(64).optional(),
  lo: z.string().max(64).optional(),
  hi: z.string().max(64).optional(),
});
const stateSchema = z.record(z.string().max(64));

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- sim_defineScenario (WRITE) --------------------------------------------
  tool(
    'sim_defineScenario',
    'Define (upsert) a named counterfactual scenario: an initial numeric state (var -> exact decimal string) and an ordered list of parameterized steps (set/add/sub/mul/div/min/max/clamp). Validated eagerly by a dry run. WRITE.',
    {
      name: z.string().min(1).max(256),
      description: z.string().max(4096).default(''),
      initialState: stateSchema.default({}),
      steps: z.array(stepSchema).max(HARD_MAX_STEPS).default([]),
      agentId: z.string().min(1).max(128),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { name: string; description: string; initialState: Record<string, string>; steps: Step[]; agentId: string; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return simTool('sim_defineScenario', corrId, async () => {
        // Fail-closed: reject a scenario that cannot run (validates vars/ops/decimals).
        runScenario(args.initialState, args.steps, DEFAULT_SCALE);
        const res = await withTxn(async (c) => {
          await c.query(
            `MERGE ${SCENARIOS} AS target
             USING (SELECT $1 AS name, $2 AS description, $3 AS initial_state, $4 AS steps, $5 AS agent_id) AS source
             ON target.name = source.name
             WHEN MATCHED THEN UPDATE SET description = source.description, initial_state = source.initial_state, steps = source.steps, updated_at = SYSUTCDATETIME()
             WHEN NOT MATCHED THEN INSERT (name, description, initial_state, steps, agent_id) VALUES (source.name, source.description, source.initial_state, source.steps, source.agent_id);`,
            [args.name, args.description, JSON.stringify(args.initialState), JSON.stringify(args.steps), args.agentId]
          );
          const r = await c.query(`SELECT scenario_id, name, created_at, updated_at FROM ${SCENARIOS} WHERE name = $1`, [args.name]);
          // steps is always replaced/written wholesale, so the returned step count is known here.
          return { ...(r.rows[0] as Record<string, unknown>), step_count: args.steps.length };
        });
        await publishSimEvent({ eventType: 'SIM_SCENARIO_DEFINED', correlationId: corrId, agentId: args.agentId, detail: { name: args.name, steps: args.steps.length } });
        return { correlationId: corrId, scenario: res };
      }, { name: args.name, steps: args.steps.length });
    }
  );

  // -- sim_run (WRITE compute) -----------------------------------------------
  tool(
    'sim_run',
    'Run a stored scenario (by id or name) deterministically with exact fixed-point arithmetic. Persists the run (final state + per-step trace) for replay and returns it. No execution — projection only. WRITE.',
    { scenarioId: z.string().uuid().optional(), name: z.string().optional(), scale: z.number().int().min(0).max(30).default(DEFAULT_SCALE), agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async (args: { scenarioId?: string; name?: string; scale: number; agentId: string; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return simTool('sim_run', corrId, async () => {
        if (!args.scenarioId && !args.name) throw new Error('Provide scenarioId or name');
        const clause = args.scenarioId ? 'scenario_id = $1' : 'name = $1';
        const key = args.scenarioId ?? args.name;
        const sc = await runReadOnly<{ scenario_id: string; initial_state: unknown; steps: unknown }>(
          `SELECT scenario_id, initial_state, steps FROM ${SCENARIOS} WHERE ${clause} ORDER BY created_at DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY`, [key]
        );
        if (sc.rowCount === 0) throw new Error(`Scenario '${key}' not found`);
        const scenario_id = sc.rows[0]!.scenario_id;
        const initial_state = parseJsonColumn<Record<string, string>>(sc.rows[0]!.initial_state);
        const steps = parseJsonColumn<Step[]>(sc.rows[0]!.steps);
        const { finalState, trace } = runScenario(initial_state, steps, args.scale);
        const ins = await withTxn((c) => c.query(
          `INSERT INTO ${RUNS} (scenario_id, final_state, trace, step_count, scale, agent_id, correlation_id)
           OUTPUT INSERTED.run_id, INSERTED.scenario_id, INSERTED.step_count, INSERTED.scale, INSERTED.created_at
           VALUES ($1, $2, $3, $4, $5, $6, $7)`,
          [scenario_id, JSON.stringify(finalState), JSON.stringify(trace), trace.length, args.scale, args.agentId, corrId]
        ));
        await publishSimEvent({ eventType: 'SIM_RUN', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, detail: { scenarioId: scenario_id, steps: trace.length } });
        return { correlationId: corrId, run: ins.rows[0], finalState, trace, shadowMode: true };
      }, { scenarioId: args.scenarioId, name: args.name });
    }
  );

  // -- sim_runAdHoc (compute; persists optionally) ---------------------------
  tool(
    'sim_runAdHoc',
    'Run an ad-hoc scenario supplied inline (not stored) with exact fixed-point arithmetic. Returns final state + trace. No persistence, no execution. READ-style compute.',
    { initialState: stateSchema.default({}), steps: z.array(stepSchema).max(HARD_MAX_STEPS).default([]), scale: z.number().int().min(0).max(30).default(DEFAULT_SCALE), correlationId: z.string().uuid().optional() },
    async (args: { initialState: Record<string, string>; steps: Step[]; scale: number; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return simTool('sim_runAdHoc', corrId, async () => {
        const { finalState, trace } = runScenario(args.initialState, args.steps, args.scale);
        return { correlationId: corrId, finalState, trace, stepCount: trace.length, shadowMode: true };
      }, { steps: args.steps.length });
    }
  );

  // -- sim_compare (READ compute) --------------------------------------------
  tool(
    'sim_compare',
    'Compare the latest runs of two stored scenarios (by name), returning exact per-variable deltas (b - a). If a scenario has no run yet, it is run on the fly. READ-ONLY compute.',
    { scenarioA: z.string().min(1).max(256), scenarioB: z.string().min(1).max(256), scale: z.number().int().min(0).max(30).default(DEFAULT_SCALE), correlationId: z.string().uuid().optional() },
    async ({ scenarioA, scenarioB, scale, correlationId }: { scenarioA: string; scenarioB: string; scale: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return simTool('sim_compare', corrId, async () => {
        const load = async (name: string): Promise<Record<string, string>> => {
          const sc = await runReadOnly<{ initial_state: unknown; steps: unknown }>(`SELECT initial_state, steps FROM ${SCENARIOS} WHERE name = $1 ORDER BY created_at DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY`, [name]);
          if (sc.rowCount === 0) throw new Error(`Scenario '${name}' not found`);
          return runScenario(parseJsonColumn<Record<string, string>>(sc.rows[0]!.initial_state), parseJsonColumn<Step[]>(sc.rows[0]!.steps), scale).finalState;
        };
        const a = await load(scenarioA);
        const b = await load(scenarioB);
        return { correlationId: corrId, scenarioA, scenarioB, diff: diffStates(a, b, scale), shadowMode: true };
      }, { scenarioA, scenarioB });
    }
  );

  // -- sim_getScenario / sim_listScenarios / sim_getRuns (READ) --------------
  tool(
    'sim_getScenario',
    'Fetch a scenario definition by id or name. READ-ONLY.',
    { scenarioId: z.string().uuid().optional(), name: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ scenarioId, name, correlationId }: { scenarioId?: string; name?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return simTool('sim_getScenario', corrId, async () => {
        if (!scenarioId && !name) throw new Error('Provide scenarioId or name');
        const clause = scenarioId ? 'scenario_id = $1' : 'name = $1';
        const res = await runReadOnly(`SELECT scenario_id, name, description, initial_state, steps, agent_id, created_at, updated_at FROM ${SCENARIOS} WHERE ${clause} ORDER BY created_at DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY`, [scenarioId ?? name]);
        const row = res.rows[0];
        const scenario = row ? { ...row, initial_state: parseJsonColumn(row['initial_state']), steps: parseJsonColumn(row['steps']) } : null;
        return { correlationId: corrId, found: res.rowCount > 0, scenario };
      }, { scenarioId, name });
    }
  );

  tool(
    'sim_listScenarios',
    'List stored scenarios (newest first). READ-ONLY.',
    { limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(100), correlationId: z.string().uuid().optional() },
    async ({ limit, correlationId }: { limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return simTool('sim_listScenarios', corrId, async () => {
        const res = await runReadOnly(`SELECT scenario_id, name, description, (SELECT COUNT_BIG(*) FROM OPENJSON(steps)) AS step_count, created_at, updated_at FROM ${SCENARIOS} ORDER BY updated_at DESC OFFSET 0 ROWS FETCH NEXT $1 ROWS ONLY`, [limit]);
        return { correlationId: corrId, scenarios: res.rows, count: res.rowCount };
      }, { limit });
    }
  );

  tool(
    'sim_getRuns',
    'List recent runs, optionally scoped to a scenario. READ-ONLY.',
    { scenarioId: z.string().uuid().optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(50), correlationId: z.string().uuid().optional() },
    async ({ scenarioId, limit, correlationId }: { scenarioId?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return simTool('sim_getRuns', corrId, async () => {
        const params: unknown[] = []; let where = '';
        if (scenarioId) { params.push(scenarioId); where = `WHERE scenario_id = $${params.length}`; }
        params.push(limit);
        const res = await runReadOnly(`SELECT run_id, scenario_id, final_state, step_count, scale, agent_id, correlation_id, created_at FROM ${RUNS} ${where} ORDER BY created_at DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`, params);
        const runs = res.rows.map((r) => ({ ...r, final_state: parseJsonColumn(r['final_state']) }));
        return { correlationId: corrId, runs, count: res.rowCount };
      }, { scenarioId, limit });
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
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4(), onsessioninitialized: (id) => { sessions.set(id, { server, transport }); }, onsessionclosed: (id) => { sessions.delete(id); } });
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
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Simulation Azure SQL connection not configured' });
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
  log('startup', 'LOW', `${SERVICE_NAME} started (shadow-mode compute only)`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
