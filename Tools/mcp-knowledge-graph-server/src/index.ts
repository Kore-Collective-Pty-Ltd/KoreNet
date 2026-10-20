/**
 * KoreNet MCP Knowledge Graph Server.
 *
 * A sovereign entity/relation graph over agent knowledge (#6, #40, #58, #96,
 * #99). Nodes are typed entities; edges are typed, weighted relations. Supports
 * neighborhood expansion, recursive traversal (thought graphs) and shortest-path
 * finding via recursive CTEs.
 *
 * GOVERNANCE (MACHINE LAW): knowledge relationships only — NO financial
 * execution. Nodes are archived (soft) rather than hard-deleted. Every mutation
 * emits an event carrying correlationId/causationId/timestampUtc/eventType.
 * Traversals are depth- and fan-out-bounded to prevent runaway queries.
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

const SERVICE_NAME = 'mcp-knowledge-graph-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const KG_EVENT_TOPIC = process.env['KG_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// ---------------------------------------------------------------------------
// Azure SQL connectivity (mssql + Entra workload identity)
// ---------------------------------------------------------------------------

const SQL_CONNECTION_STRING =
  process.env['KG_SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER']; // e.g. korenet-sql-san-prod.database.windows.net
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_AAD_SCOPE = 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['KG_STATEMENT_TIMEOUT_MS'] ?? '20000', 10);
const POOL_MAX = parseInt(process.env['KG_POOL_MAX'] ?? '5', 10);
const SCHEMA = process.env['KG_SCHEMA'] ?? 'knowledge_graph';
const HARD_MAX_ROWS = 5000;
const HARD_MAX_DEPTH = 12;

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

async function publishKgEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !KG_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(KG_EVENT_TOPIC);
  try { await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, agentId: evt.agentId, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } }); }
  catch (err: unknown) { await routeError(evt.correlationId, 'KG_EVENT_PUBLISH_FAILED', `kg event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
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
    throw new Error('KnowledgeGraph Azure SQL is not configured: set KG_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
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
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'KG_POOL_ERROR', `Pool error: ${err.message}`); });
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
const NODES = `"${S}"."nodes"`;
const EDGES = `"${S}"."edges"`;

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

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) { if (current instanceof Error) { if (current.message) parts.push(current.message); for (const key of PG_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; } current = (current as { cause?: unknown }).cause; } else { parts.push(String(current)); current = undefined; } depth += 1; }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function kTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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

  // -- kg_upsertNode (WRITE) -------------------------------------------------
  tool(
    'kg_upsertNode',
    'Create or update a graph node (upsert on kind+label). WRITE.',
    { kind: z.string().min(1).max(128), label: z.string().min(1).max(512), properties: z.record(z.unknown()).default({}), agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ kind, label, properties, agentId, correlationId }: { kind: string; label: string; properties: Record<string, unknown>; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_upsertNode', corrId, async () => {
        const res = await withTxn(async (c) => {
          await c.query(
            `MERGE INTO ${NODES} AS t
             USING (SELECT $1 AS kind, $2 AS label, $3 AS properties, $4 AS agent_id) AS s
             ON (t.kind = s.kind AND t.label = s.label)
             WHEN MATCHED THEN UPDATE SET properties = s.properties, status = 'active', updated_at = SYSUTCDATETIME()
             WHEN NOT MATCHED THEN INSERT (kind, label, properties, agent_id) VALUES (s.kind, s.label, s.properties, s.agent_id);`,
            [kind, label, JSON.stringify(properties), agentId]
          );
          return c.query(`SELECT node_id, kind, label, properties, status, created_at, updated_at FROM ${NODES} WHERE kind = $1 AND label = $2`, [kind, label]);
        });
        await publishKgEvent({ eventType: 'KG_NODE_UPSERTED', correlationId: corrId, agentId, detail: { kind, label } });
        return { correlationId: corrId, node: res.rows[0] };
      }, { kind, label });
    }
  );

  // -- kg_relate (WRITE) -----------------------------------------------------
  tool(
    'kg_relate',
    'Create or update a directed, weighted relation between two nodes (upsert on from+to+relType). Both nodes must exist. WRITE.',
    { fromNode: z.string().uuid(), toNode: z.string().uuid(), relType: z.string().min(1).max(128), weight: z.number().default(1.0), properties: z.record(z.unknown()).default({}), agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ fromNode, toNode, relType, weight, properties, agentId, correlationId }: { fromNode: string; toNode: string; relType: string; weight: number; properties: Record<string, unknown>; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_relate', corrId, async () => {
        if (fromNode === toNode) throw new Error('Self-loops are not permitted');
        const res = await withTxn((c) => c.query(
          `MERGE INTO ${EDGES} AS t
           USING (SELECT $1 AS from_node, $2 AS to_node, $3 AS rel_type, $4 AS weight, $5 AS properties, $6 AS agent_id) AS s
           ON (t.from_node = s.from_node AND t.to_node = s.to_node AND t.rel_type = s.rel_type)
           WHEN MATCHED THEN UPDATE SET weight = s.weight, properties = s.properties
           WHEN NOT MATCHED THEN INSERT (from_node, to_node, rel_type, weight, properties, agent_id) VALUES (s.from_node, s.to_node, s.rel_type, s.weight, s.properties, s.agent_id)
           OUTPUT INSERTED.edge_id, INSERTED.from_node, INSERTED.to_node, INSERTED.rel_type, INSERTED.weight, INSERTED.created_at;`,
          [fromNode, toNode, relType, weight, JSON.stringify(properties), agentId]
        ));
        await publishKgEvent({ eventType: 'KG_EDGE_UPSERTED', correlationId: corrId, agentId, detail: { relType } });
        return { correlationId: corrId, edge: res.rows[0] };
      }, { relType });
    }
  );

  // -- kg_getNode (READ) -----------------------------------------------------
  tool(
    'kg_getNode',
    'Fetch a node by node_id, or by kind+label. READ-ONLY.',
    { nodeId: z.string().uuid().optional(), kind: z.string().optional(), label: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ nodeId, kind, label, correlationId }: { nodeId?: string; kind?: string; label?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_getNode', corrId, async () => {
        let res;
        if (nodeId) res = await runReadOnly(`SELECT TOP 1 * FROM ${NODES} WHERE node_id = $1`, [nodeId]);
        else if (kind && label) res = await runReadOnly(`SELECT TOP 1 * FROM ${NODES} WHERE kind = $1 AND label = $2`, [kind, label]);
        else throw new Error('Provide nodeId, or both kind and label');
        return { correlationId: corrId, found: res.rowCount > 0, node: res.rows[0] ?? null };
      }, { nodeId, kind, label });
    }
  );

  // -- kg_query (READ) -------------------------------------------------------
  tool(
    'kg_query',
    'Find active nodes by kind and/or label prefix and/or a JSON property match. READ-ONLY.',
    { kind: z.string().optional(), labelPrefix: z.string().optional(), propertyContains: z.record(z.unknown()).optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(100), correlationId: z.string().uuid().optional() },
    async ({ kind, labelPrefix, propertyContains, limit, correlationId }: { kind?: string; labelPrefix?: string; propertyContains?: Record<string, unknown>; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_query', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [`status = 'active'`];
        if (kind) { params.push(kind); where.push(`kind = $${params.length}`); }
        if (labelPrefix) { params.push(`${labelPrefix}%`); where.push(`label LIKE $${params.length}`); }
        if (propertyContains && Object.keys(propertyContains).length > 0) { params.push(JSON.stringify(propertyContains)); where.push(`NOT EXISTS (SELECT 1 FROM OPENJSON($${params.length}) AS req WHERE COALESCE(JSON_VALUE(n.properties, '$.' + req.[key]), JSON_QUERY(n.properties, '$.' + req.[key])) IS NULL OR (req.[type] < 4 AND JSON_VALUE(n.properties, '$.' + req.[key]) <> req.[value]))`); }
        params.push(limit);
        const res = await runReadOnly(`SELECT node_id, kind, label, properties, created_at FROM ${NODES} AS n WHERE ${where.join(' AND ')} ORDER BY updated_at DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`, params);
        return { correlationId: corrId, nodes: res.rows, count: res.rowCount };
      }, { kind, labelPrefix });
    }
  );

  // -- kg_neighbors (READ) ---------------------------------------------------
  tool(
    'kg_neighbors',
    'Return the 1-hop neighborhood of a node. direction: out | in | both. Optionally filter by relType. READ-ONLY.',
    { nodeId: z.string().uuid(), direction: z.enum(['out', 'in', 'both']).default('both'), relType: z.string().optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(200), correlationId: z.string().uuid().optional() },
    async ({ nodeId, direction, relType, limit, correlationId }: { nodeId: string; direction: string; relType?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_neighbors', corrId, async () => {
        const params: unknown[] = [nodeId];
        let relFilter = '';
        if (relType) { params.push(relType); relFilter = `AND e.rel_type = $${params.length}`; }
        const dirClause = direction === 'out' ? 'e.from_node = $1' : direction === 'in' ? 'e.to_node = $1' : '(e.from_node = $1 OR e.to_node = $1)';
        params.push(limit);
        const res = await runReadOnly(
          `SELECT e.edge_id, e.from_node, e.to_node, e.rel_type, e.weight,
                  n.node_id AS neighbor_id, n.kind AS neighbor_kind, n.label AS neighbor_label
           FROM ${EDGES} e
           JOIN ${NODES} n ON n.node_id = CASE WHEN e.from_node = $1 THEN e.to_node ELSE e.from_node END
           WHERE ${dirClause} ${relFilter} AND n.status = 'active'
           ORDER BY e.weight DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`,
          params
        );
        return { correlationId: corrId, nodeId, direction, neighbors: res.rows, count: res.rowCount };
      }, { nodeId, direction });
    }
  );

  // -- kg_traverse (READ, recursive #40) -------------------------------------
  tool(
    'kg_traverse',
    'Recursively traverse outward from a node up to maxDepth hops (thought graph). Cycle-safe. Returns reachable nodes with their depth and the path taken. READ-ONLY.',
    { startNode: z.string().uuid(), maxDepth: z.number().int().min(1).max(HARD_MAX_DEPTH).default(3), relType: z.string().optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(500), correlationId: z.string().uuid().optional() },
    async ({ startNode, maxDepth, relType, limit, correlationId }: { startNode: string; maxDepth: number; relType?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_traverse', corrId, async () => {
        const params: unknown[] = [startNode, maxDepth];
        let relFilter = '';
        if (relType) { params.push(relType); relFilter = `AND e.rel_type = $${params.length}`; }
        params.push(limit);
        const res = await runReadOnly(
          `WITH walk AS (
             SELECT n.node_id, n.kind, n.label, 0 AS depth, CONVERT(nvarchar(max), N'["' + CONVERT(nvarchar(36), n.node_id) + N'"]') AS path
             FROM ${NODES} n WHERE n.node_id = $1
             UNION ALL
             SELECT n2.node_id, n2.kind, n2.label, w.depth + 1, LEFT(w.path, LEN(w.path) - 1) + N',"' + CONVERT(nvarchar(36), n2.node_id) + N'"]'
             FROM walk w
             JOIN ${EDGES} e ON e.from_node = w.node_id ${relFilter}
             JOIN ${NODES} n2 ON n2.node_id = e.to_node AND n2.status = 'active'
             WHERE w.depth < $2 AND CHARINDEX(CONVERT(nvarchar(36), n2.node_id), w.path) = 0
           )
           SELECT node_id, kind, label, depth, path FROM walk ORDER BY depth, label OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`,
          params
        );
        return { correlationId: corrId, startNode, maxDepth, reached: res.rows, count: res.rowCount };
      }, { startNode, maxDepth });
    }
  );

  // -- kg_findPath (READ, recursive) -----------------------------------------
  tool(
    'kg_findPath',
    'Find a shortest directed path (fewest hops) from startNode to endNode up to maxDepth. Cycle-safe. Returns the node path or null. READ-ONLY.',
    { startNode: z.string().uuid(), endNode: z.string().uuid(), maxDepth: z.number().int().min(1).max(HARD_MAX_DEPTH).default(6), relType: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ startNode, endNode, maxDepth, relType, correlationId }: { startNode: string; endNode: string; maxDepth: number; relType?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_findPath', corrId, async () => {
        const params: unknown[] = [startNode, endNode, maxDepth];
        let relFilter = '';
        if (relType) { params.push(relType); relFilter = `AND e.rel_type = $${params.length}`; }
        const res = await runReadOnly(
          `WITH walk AS (
             SELECT CONVERT(uniqueidentifier, $1) AS node_id, 0 AS depth, CONVERT(nvarchar(max), N'["' + CONVERT(nvarchar(36), CONVERT(uniqueidentifier, $1)) + N'"]') AS path
             UNION ALL
             SELECT e.to_node, w.depth + 1, LEFT(w.path, LEN(w.path) - 1) + N',"' + CONVERT(nvarchar(36), e.to_node) + N'"]'
             FROM walk w
             JOIN ${EDGES} e ON e.from_node = w.node_id ${relFilter}
             WHERE w.depth < $3 AND CHARINDEX(CONVERT(nvarchar(36), e.to_node), w.path) = 0 AND w.node_id <> CONVERT(uniqueidentifier, $2)
           )
           SELECT TOP 1 path, depth FROM walk WHERE node_id = CONVERT(uniqueidentifier, $2) ORDER BY depth ASC`,
          params
        );
        return { correlationId: corrId, found: res.rowCount > 0, path: res.rows[0]?.['path'] ?? null, hops: res.rows[0]?.['depth'] ?? null };
      }, { startNode, endNode, maxDepth });
    }
  );

  // -- kg_archiveNode (WRITE soft-delete) ------------------------------------
  tool(
    'kg_archiveNode',
    'Archive a node (soft-delete: status=archived). Edges remain for provenance. Never hard-deletes. WRITE.',
    { nodeId: z.string().uuid(), agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ nodeId, agentId, correlationId }: { nodeId: string; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_archiveNode', corrId, async () => {
        const res = await withTxn(async (c) => {
          const u = await c.query(`UPDATE ${NODES} SET status = 'archived' WHERE node_id = $1 AND status = 'active'`, [nodeId]);
          if (u.rowCount === 0) return u;
          return c.query(`SELECT node_id, status FROM ${NODES} WHERE node_id = $1`, [nodeId]);
        });
        if (res.rowCount === 0) throw new Error(`Node ${nodeId} not found or already archived`);
        await publishKgEvent({ eventType: 'KG_NODE_ARCHIVED', correlationId: corrId, agentId, detail: { nodeId } });
        return { correlationId: corrId, node: res.rows[0] };
      }, { nodeId });
    }
  );

  // -- kg_stats (READ) -------------------------------------------------------
  tool(
    'kg_stats',
    'Graph statistics: node counts by kind/status and edge counts by rel_type. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return kTool('kg_stats', corrId, async () => {
        const nodes = await runReadOnly(`SELECT kind, status, COUNT(*) AS count FROM ${NODES} GROUP BY kind, status ORDER BY kind, status`, []);
        const edges = await runReadOnly(`SELECT rel_type, COUNT(*) AS count FROM ${EDGES} GROUP BY rel_type ORDER BY count DESC`, []);
        return { correlationId: corrId, nodesByKind: nodes.rows, edgesByType: edges.rows };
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Knowledge Graph Azure SQL connection not configured' });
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
