/**
 * KoreNet MCP Multi-Agent Coordinator Server — fleet cognition.
 *
 * The mesh coordination brain (#45,#54,#56-#59,#68,#69,#6). Provides a
 * capability directory, a coordination task board with load-aware routing, and
 * a collective-decision quorum with weighted voting and automatic tally.
 *
 * GOVERNANCE (MACHINE LAW): coordination state only — NO financial execution.
 * Tasks never represent money movement. Task claiming is atomic (a task can be
 * claimed by exactly one agent). Every mutation emits an event carrying
 * correlationId/causationId/timestampUtc/eventType. Fails closed.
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
import { Pool } from 'pg';
import type { PoolClient, PoolConfig, QueryResultRow } from 'pg';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-coordinator-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const COORD_EVENT_TOPIC = process.env['COORD_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const PG_CONNECTION_STRING = process.env['COORD_PG_CONNECTION_STRING'] ?? process.env['POSTGRES_CONNECTION_STRING'] ?? process.env['PG_CONNECTION_STRING'] ?? process.env['DATABASE_URL'];
const PG_HOST = process.env['PGHOST'];
const PG_PORT = parseInt(process.env['PGPORT'] ?? '5432', 10);
const PG_DATABASE = process.env['PGDATABASE'];
const PG_USER = process.env['PGUSER'];
const PG_AAD_SCOPE = process.env['POSTGRES_AAD_SCOPE'] ?? 'https://ossrdbms-aad.database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['COORD_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['COORD_POOL_MAX'] ?? '5', 10);
const SCHEMA = process.env['COORD_SCHEMA'] ?? 'coord_mesh';
const HARD_MAX_ROWS = 1000;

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

async function publishCoordEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !COORD_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(COORD_EVENT_TOPIC);
  try { await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, agentId: evt.agentId, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } }); }
  catch (err: unknown) { await routeError(evt.correlationId, 'COORD_EVENT_PUBLISH_FAILED', `coord event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
  finally { await sender.close(); }
}

let pool: Pool | undefined;
function poolConfigured(): boolean { return Boolean(PG_CONNECTION_STRING || (PG_HOST && PG_DATABASE && PG_USER)); }

async function getPool(): Promise<Pool> {
  if (pool) return pool;
  if (!poolConfigured()) throw new Error('Coordinator PostgreSQL is not configured: set COORD_PG_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING), or PGHOST/PGDATABASE/PGUSER');
  const base: PoolConfig = { max: POOL_MAX, statement_timeout: STATEMENT_TIMEOUT_MS, idle_in_transaction_session_timeout: STATEMENT_TIMEOUT_MS, application_name: SERVICE_NAME };
  if (PG_CONNECTION_STRING) { pool = new Pool({ ...base, connectionString: PG_CONNECTION_STRING }); }
  else { pool = new Pool({ ...base, host: PG_HOST, port: PG_PORT, database: PG_DATABASE, user: PG_USER, ssl: { rejectUnauthorized: true }, password: async (): Promise<string> => { const token = await credential.getToken(PG_AAD_SCOPE); if (!token?.token) throw new Error(`Failed to acquire Entra token for scope ${PG_AAD_SCOPE}`); return token.token; } }); }
  pool.on('error', (err: Error) => { void routeError(uuidv4(), 'COORD_POOL_ERROR', `Idle client error: ${err.message}`); });
  return pool;
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string { if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`); if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`); return value; }
const S = assertIdentifier('schema', SCHEMA);
const AGENTS = `"${S}"."agents"`;
const TASKS = `"${S}"."tasks"`;
const PROPOSALS = `"${S}"."proposals"`;
const VOTES = `"${S}"."votes"`;

async function runReadOnly<T extends QueryResultRow = QueryResultRow>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: PoolClient = await (await getPool()).connect();
  try { await client.query('BEGIN TRANSACTION READ ONLY'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const result = await client.query<T>({ text: sql, values: params }); return { rows: result.rows, rowCount: result.rows.length }; }
  finally { try { await client.query('ROLLBACK'); } catch { /* gone */ } client.release(); }
}

async function withTxn<T>(fn: (client: PoolClient) => Promise<T>): Promise<T> {
  const client: PoolClient = await (await getPool()).connect();
  try { await client.query('BEGIN'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const r = await fn(client); await client.query('COMMIT'); return r; }
  catch (err) { try { await client.query('ROLLBACK'); } catch { /* gone */ } throw err; }
  finally { client.release(); }
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) { if (current instanceof Error) { if (current.message) parts.push(current.message); for (const key of PG_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; } current = (current as { cause?: unknown }).cause; } else { parts.push(String(current)); current = undefined; } depth += 1; }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function cTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try { const data = await op(); log(correlationId, 'LOW', tool, context); return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] }; }
  catch (err: unknown) { const { message, detail } = describeError(err); await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail }); return createToolFailureResult(tool, correlationId, { context, detail }, err); }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- coord_registerAgent: upsert into capability directory (WRITE) ---------
  tool(
    'coord_registerAgent',
    'Register or update an agent in the capability directory (upsert). Refreshes capabilities, role, status, concurrency and last_seen. WRITE.',
    { agentId: z.string().min(1).max(128), role: z.string().max(64).default('worker'), capabilities: z.array(z.string().max(64)).max(128).default([]), status: z.enum(['online', 'busy', 'draining', 'offline']).default('online'), maxConcurrency: z.number().int().min(0).max(1000).default(4), metadata: z.record(z.unknown()).default({}), correlationId: z.string().uuid().optional() },
    async (args: { agentId: string; role: string; capabilities: string[]; status: string; maxConcurrency: number; metadata: Record<string, unknown>; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return cTool('coord_registerAgent', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `INSERT INTO ${AGENTS} (agent_id, role, capabilities, status, max_concurrency, metadata, last_seen_at)
           VALUES ($1, $2, $3, $4, $5, $6::jsonb, now())
           ON CONFLICT (agent_id) DO UPDATE SET role = EXCLUDED.role, capabilities = EXCLUDED.capabilities, status = EXCLUDED.status, max_concurrency = EXCLUDED.max_concurrency, metadata = EXCLUDED.metadata, last_seen_at = now()
           RETURNING agent_id, role, capabilities, status, max_concurrency, registered_at, last_seen_at`,
          [args.agentId, args.role, args.capabilities, args.status, args.maxConcurrency, JSON.stringify(args.metadata)]
        ));
        await publishCoordEvent({ eventType: 'AGENT_REGISTERED', correlationId: corrId, agentId: args.agentId, detail: { capabilities: args.capabilities, status: args.status } });
        return { correlationId: corrId, agent: res.rows[0] };
      }, { agentId: args.agentId });
    }
  );

  // -- coord_listAgents: directory query (READ-ONLY) -------------------------
  tool(
    'coord_listAgents',
    'List registered agents, optionally filtered by required capability or status. Includes each agent active task load. READ-ONLY.',
    { capability: z.string().optional(), status: z.enum(['online', 'busy', 'draining', 'offline']).optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(200), correlationId: z.string().uuid().optional() },
    async ({ capability, status, limit, correlationId }: { capability?: string; status?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_listAgents', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (capability) { params.push([capability]); where.push(`a.capabilities @> $${params.length}`); }
        if (status) { params.push(status); where.push(`a.status = $${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(
          `SELECT a.agent_id, a.role, a.capabilities, a.status, a.max_concurrency, a.last_seen_at,
                  (SELECT COUNT(*) FROM ${TASKS} t WHERE t.assignee = a.agent_id AND t.status IN ('claimed','in-progress'))::int AS active_load
           FROM ${AGENTS} a ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY a.last_seen_at DESC LIMIT $${params.length}`, params);
        return { correlationId: corrId, agents: res.rows, count: res.rowCount };
      }, { capability, status });
    }
  );

  // -- coord_createTask: post to the task board (WRITE) ----------------------
  tool(
    'coord_createTask',
    'Post a coordination task to the board. Tasks describe WORK ONLY and never money movement. WRITE.',
    { title: z.string().min(1).max(256), description: z.string().max(8192).default(''), requiredCapabilities: z.array(z.string().max(64)).max(64).default([]), priority: z.number().int().min(1).max(10).default(5), createdBy: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async (args: { title: string; description: string; requiredCapabilities: string[]; priority: number; createdBy: string; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return cTool('coord_createTask', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `INSERT INTO ${TASKS} (title, description, required_capabilities, priority, created_by, correlation_id)
           VALUES ($1, $2, $3, $4, $5, $6) RETURNING task_id, title, status, priority, required_capabilities, created_at`,
          [args.title, args.description, args.requiredCapabilities, args.priority, args.createdBy, corrId]
        ));
        await publishCoordEvent({ eventType: 'TASK_CREATED', correlationId: corrId, agentId: args.createdBy, detail: { taskId: res.rows[0]?.['task_id'], priority: args.priority } });
        return { correlationId: corrId, task: res.rows[0] };
      }, { title: args.title, priority: args.priority });
    }
  );

  // -- coord_claimTask: atomically claim a pending task (WRITE) ---------------
  tool(
    'coord_claimTask',
    'Atomically claim a pending task for an agent. If taskId is omitted, claims the highest-priority pending task whose required capabilities the agent satisfies. Only one agent can win. WRITE.',
    { agentId: z.string().min(1).max(128), taskId: z.string().uuid().optional(), correlationId: z.string().uuid().optional() },
    async ({ agentId, taskId, correlationId }: { agentId: string; taskId?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_claimTask', corrId, async () => {
        const claimed = await withTxn(async (c) => {
          // Confirm the agent is registered (fail-closed on unknown agent).
          const ag = await c.query<{ capabilities: string[] }>(`SELECT capabilities FROM ${AGENTS} WHERE agent_id = $1`, [agentId]);
          if (ag.rowCount === 0) throw new Error(`Agent '${agentId}' is not registered`);
          const caps = ag.rows[0]!.capabilities;
          // Lock the candidate row(s) with SKIP LOCKED so concurrent claims never collide.
          const sel = taskId
            ? await c.query(`SELECT task_id FROM ${TASKS} WHERE task_id = $1 AND status = 'pending' FOR UPDATE SKIP LOCKED`, [taskId])
            : await c.query(`SELECT task_id FROM ${TASKS} WHERE status = 'pending' AND (required_capabilities <@ $1) ORDER BY priority DESC, created_at ASC FOR UPDATE SKIP LOCKED LIMIT 1`, [caps]);
          if (sel.rowCount === 0) return null;
          const id = sel.rows[0]!['task_id'];
          const upd = await c.query(`UPDATE ${TASKS} SET status = 'claimed', assignee = $2, claimed_at = now() WHERE task_id = $1 RETURNING task_id, title, status, assignee, claimed_at`, [id, agentId]);
          return upd.rows[0];
        });
        if (!claimed) return { correlationId: corrId, claimed: false, reason: 'no matching pending task available' };
        await publishCoordEvent({ eventType: 'TASK_CLAIMED', correlationId: corrId, agentId, detail: { taskId: claimed['task_id'] } });
        return { correlationId: corrId, claimed: true, task: claimed };
      }, { agentId, taskId });
    }
  );

  // -- coord_updateTask: advance task status (WRITE) -------------------------
  tool(
    'coord_updateTask',
    'Update a task status (in-progress/done/failed/cancelled) and optionally attach a result. Only the assignee (or an admin note) should advance a task. WRITE.',
    { taskId: z.string().uuid(), status: z.enum(['in-progress', 'done', 'failed', 'cancelled']), agentId: z.string().min(1).max(128), result: z.record(z.unknown()).optional(), correlationId: z.string().uuid().optional() },
    async ({ taskId, status, agentId, result, correlationId }: { taskId: string; status: string; agentId: string; result?: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_updateTask', corrId, async () => {
        const terminal = status === 'done' || status === 'failed' || status === 'cancelled';
        const res = await withTxn((c) => c.query(
          `UPDATE ${TASKS} SET status = $2, result = COALESCE($3::jsonb, result), finished_at = CASE WHEN $4 THEN now() ELSE finished_at END
           WHERE task_id = $1 RETURNING task_id, status, assignee, finished_at`,
          [taskId, status, result ? JSON.stringify(result) : null, terminal]
        ));
        if (res.rowCount === 0) throw new Error(`Task ${taskId} not found`);
        await publishCoordEvent({ eventType: 'TASK_UPDATED', correlationId: corrId, agentId, detail: { taskId, status } });
        return { correlationId: corrId, task: res.rows[0] };
      }, { taskId, status });
    }
  );

  // -- coord_getTasks: browse task board (READ-ONLY) ------------------------
  tool(
    'coord_getTasks',
    'List tasks filtered by status / assignee, priority-ordered. READ-ONLY.',
    { status: z.enum(['pending', 'claimed', 'in-progress', 'done', 'failed', 'cancelled']).optional(), assignee: z.string().optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(100), correlationId: z.string().uuid().optional() },
    async ({ status, assignee, limit, correlationId }: { status?: string; assignee?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_getTasks', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (status) { params.push(status); where.push(`status = $${params.length}`); }
        if (assignee) { params.push(assignee); where.push(`assignee = $${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(`SELECT task_id, title, description, required_capabilities, priority, status, assignee, result, created_by, created_at, updated_at, claimed_at, finished_at FROM ${TASKS} ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY priority DESC, created_at ASC LIMIT $${params.length}`, params);
        return { correlationId: corrId, tasks: res.rows, count: res.rowCount };
      }, { status, assignee });
    }
  );

  // -- coord_route: load-aware routing recommendation (READ-ONLY, #6/#57) ----
  tool(
    'coord_route',
    'Recommend the best online agent(s) for a set of required capabilities, ranked by lowest active load then most spare capacity. Advisory routing — does not assign. READ-ONLY.',
    { requiredCapabilities: z.array(z.string().max(64)).max(64).default([]), topN: z.number().int().min(1).max(50).default(3), correlationId: z.string().uuid().optional() },
    async ({ requiredCapabilities, topN, correlationId }: { requiredCapabilities: string[]; topN: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_route', corrId, async () => {
        const res = await runReadOnly(
          `SELECT a.agent_id, a.capabilities, a.max_concurrency, a.status,
                  (SELECT COUNT(*) FROM ${TASKS} t WHERE t.assignee = a.agent_id AND t.status IN ('claimed','in-progress'))::int AS active_load,
                  (a.max_concurrency - (SELECT COUNT(*) FROM ${TASKS} t WHERE t.assignee = a.agent_id AND t.status IN ('claimed','in-progress')))::int AS spare_capacity
           FROM ${AGENTS} a
           WHERE a.status = 'online' AND ($1::text[] = '{}' OR a.capabilities @> $1)
           ORDER BY active_load ASC, spare_capacity DESC, a.last_seen_at DESC
           LIMIT $2`,
          [requiredCapabilities, topN]
        );
        return { correlationId: corrId, requiredCapabilities, candidates: res.rows, count: res.rowCount };
      }, { requiredCapabilities, topN });
    }
  );

  // -- coord_openProposal: open a collective decision (WRITE, #54) -----------
  tool(
    'coord_openProposal',
    'Open a collective decision proposal with >=2 options and a quorum threshold. Agents vote via coord_vote. WRITE.',
    { topic: z.string().min(1).max(512), options: z.array(z.string().min(1).max(256)).min(2).max(32), quorum: z.number().int().min(1).max(1000).default(3), createdBy: z.string().min(1).max(128), deadlineSeconds: z.number().int().min(0).max(2592000).optional(), correlationId: z.string().uuid().optional() },
    async ({ topic, options, quorum, createdBy, deadlineSeconds, correlationId }: { topic: string; options: string[]; quorum: number; createdBy: string; deadlineSeconds?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_openProposal', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `INSERT INTO ${PROPOSALS} (topic, options, quorum, created_by, correlation_id, deadline)
           VALUES ($1, $2, $3, $4, $5, CASE WHEN $6::int IS NULL THEN NULL ELSE now() + ($6 || ' seconds')::interval END)
           RETURNING proposal_id, topic, options, quorum, status, deadline, created_at`,
          [topic, options, quorum, createdBy, corrId, deadlineSeconds ?? null]
        ));
        await publishCoordEvent({ eventType: 'PROPOSAL_OPENED', correlationId: corrId, agentId: createdBy, detail: { proposalId: res.rows[0]?.['proposal_id'], quorum } });
        return { correlationId: corrId, proposal: res.rows[0] };
      }, { topic, quorum });
    }
  );

  // -- coord_vote: cast a weighted vote + auto-tally (WRITE, #54) -------------
  tool(
    'coord_vote',
    'Cast (or update) a weighted vote on an open proposal. When total votes reach quorum, the winning option is tallied and the proposal is decided automatically. Idempotent per agent. WRITE.',
    { proposalId: z.string().uuid(), agentId: z.string().min(1).max(128), choice: z.string().min(1).max(256), weight: z.number().int().min(1).max(1000).default(1), correlationId: z.string().uuid().optional() },
    async ({ proposalId, agentId, choice, weight, correlationId }: { proposalId: string; agentId: string; choice: string; weight: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_vote', corrId, async () => {
        const outcome = await withTxn(async (c) => {
          const prop = await c.query<{ options: string[]; quorum: number; status: string; deadline: string | null }>(`SELECT options, quorum, status, deadline FROM ${PROPOSALS} WHERE proposal_id = $1 FOR UPDATE`, [proposalId]);
          if (prop.rowCount === 0) throw new Error(`Proposal ${proposalId} not found`);
          const p = prop.rows[0]!;
          if (p.status !== 'open') throw new Error(`Proposal ${proposalId} is ${p.status}, not open`);
          if (!p.options.includes(choice)) throw new Error(`Invalid choice '${choice}'. Options: ${p.options.join(', ')}`);
          if (p.deadline && new Date(p.deadline).getTime() < Date.now()) {
            await c.query(`UPDATE ${PROPOSALS} SET status = 'expired', decided_at = now() WHERE proposal_id = $1`, [proposalId]);
            return { decided: false, expired: true };
          }
          await c.query(
            `INSERT INTO ${VOTES} (proposal_id, agent_id, choice, weight, correlation_id) VALUES ($1, $2, $3, $4, $5)
             ON CONFLICT (proposal_id, agent_id) DO UPDATE SET choice = EXCLUDED.choice, weight = EXCLUDED.weight, voted_at = now()`,
            [proposalId, agentId, choice, weight, corrId]
          );
          const tally = await c.query<{ choice: string; votes: string; weight: string }>(`SELECT choice, COUNT(*)::text AS votes, SUM(weight)::text AS weight FROM ${VOTES} WHERE proposal_id = $1 GROUP BY choice ORDER BY SUM(weight) DESC, COUNT(*) DESC`, [proposalId]);
          const totalVoters = tally.rows.reduce((a, r) => a + parseInt(r.votes, 10), 0);
          const tallyOut = tally.rows.map((r) => ({ choice: r.choice, votes: parseInt(r.votes, 10), weight: parseInt(r.weight, 10) }));
          if (totalVoters >= p.quorum && tallyOut.length > 0) {
            const winner = tallyOut[0]!;
            await c.query(`UPDATE ${PROPOSALS} SET status = 'decided', decision = $2, decided_at = now() WHERE proposal_id = $1`, [proposalId, winner.choice]);
            return { decided: true, decision: winner.choice, tally: tallyOut, totalVoters };
          }
          return { decided: false, tally: tallyOut, totalVoters, quorum: p.quorum };
        });
        await publishCoordEvent({ eventType: 'PROPOSAL_VOTE', correlationId: corrId, agentId, detail: { proposalId, choice, ...outcome } });
        return { correlationId: corrId, proposalId, ...outcome };
      }, { proposalId, agentId, choice });
    }
  );

  // -- coord_getProposal: proposal status + tally (READ-ONLY) ----------------
  tool(
    'coord_getProposal',
    'Fetch a proposal with its current vote tally. READ-ONLY.',
    { proposalId: z.string().uuid(), correlationId: z.string().uuid().optional() },
    async ({ proposalId, correlationId }: { proposalId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_getProposal', corrId, async () => {
        const prop = await runReadOnly(`SELECT * FROM ${PROPOSALS} WHERE proposal_id = $1 LIMIT 1`, [proposalId]);
        if (prop.rowCount === 0) return { correlationId: corrId, found: false };
        const tally = await runReadOnly(`SELECT choice, COUNT(*)::int AS votes, SUM(weight)::int AS weight FROM ${VOTES} WHERE proposal_id = $1 GROUP BY choice ORDER BY SUM(weight) DESC`, [proposalId]);
        return { correlationId: corrId, found: true, proposal: prop.rows[0], tally: tally.rows };
      }, { proposalId });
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, postgresConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Coordinator PostgreSQL connection not configured' });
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
