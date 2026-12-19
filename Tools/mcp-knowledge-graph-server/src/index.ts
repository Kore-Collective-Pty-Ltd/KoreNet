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
 * Storage: Azure SQL, schema brain_knowledge_graph (010_consolidated.sql,
 * evolved by db/azure-sql/155_knowledge_graph.sql). Recursive CTEs run with
 * OPTION (MAXRECURSION HARD_MAX_DEPTH).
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
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';
import { assertIdentifier, createSqlDb, describeError, resolveConnectionString } from './sqlDb.js';
import type { Row } from './sqlDb.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-knowledge-graph-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const KG_EVENT_TOPIC = process.env['KG_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SQL_CONNECTION_STRING = resolveConnectionString('KG_SQL_CONNECTION_STRING');
const SQL_SERVER = process.env['SQL_SERVER'];
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_USER = process.env['SQL_USER'];
const STATEMENT_TIMEOUT_MS = parseInt(process.env['KG_STATEMENT_TIMEOUT_MS'] ?? '20000', 10);
const POOL_MAX = parseInt(process.env['KG_POOL_MAX'] ?? '5', 10);
const SCHEMA = process.env['KG_SCHEMA'] ?? 'brain_knowledge_graph';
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

const db = createSqlDb({
  serviceName: SERVICE_NAME,
  connectionString: SQL_CONNECTION_STRING,
  server: SQL_SERVER,
  port: SQL_PORT,
  database: SQL_DATABASE,
  user: SQL_USER,
  statementTimeoutMs: STATEMENT_TIMEOUT_MS,
  poolMax: POOL_MAX,
  // jsonb columns stored as NVARCHAR(MAX) JSON.
  jsonColumns: ['properties'],
  uuidColumns: ['node_id', 'edge_id', 'from_node', 'to_node', 'neighbor_id'],
  onPoolError: (message: string) => { void routeError(uuidv4(), 'KG_POOL_ERROR', message); },
});
const poolConfigured = (): boolean => db.configured();
const runReadOnly = db.runReadOnly;
const withTxn = db.withTxn;

const S = assertIdentifier('schema', SCHEMA);
const NODES = `[${S}].[nodes]`;
const EDGES = `[${S}].[edges]`;
const BIN = 'COLLATE Latin1_General_100_BIN2';
// Recursion bound for traversal CTEs; equals the tools' maxDepth ceiling.
const MAX_RECURSION = HARD_MAX_DEPTH;

/** Convert a materialised CTE path ('/ID/ID/') into the former uuid[] shape (lower-case ids). */
function pathToArray(path: unknown): string[] | null {
  if (typeof path !== 'string') return null;
  return path.split('/').filter(Boolean).map((p) => p.toLowerCase());
}

/** PostgreSQL jsonb @> containment semantics, used for nested (object/array) property filters. */
export function jsonContains(container: unknown, contained: unknown): boolean {
  if (Array.isArray(contained)) {
    if (!Array.isArray(container)) return false;
    return contained.every((c) => container.some((x) => jsonContains(x, c)));
  }
  if (contained !== null && typeof contained === 'object') {
    if (container === null || typeof container !== 'object' || Array.isArray(container)) return false;
    return Object.entries(contained as Record<string, unknown>).every(([k, v]) => Object.prototype.hasOwnProperty.call(container, k) && jsonContains((container as Record<string, unknown>)[k], v));
  }
  if (typeof contained === 'number' && typeof container === 'number') return container === contained;
  return container === contained;
}

async function kTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try { const data = await op(); log(correlationId, 'LOW', tool, context); return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] }; }
  catch (err: unknown) { const { message, detail } = describeError(err); await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail }); return createToolFailureResult(tool, correlationId, { context, detail }, err); }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

export function createMcpServer(): McpServer {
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
        // Explicit NEWID()/SYSUTCDATETIME() so the upsert does not depend on column defaults.
        const res = await withTxn((c) => c.query(
          `MERGE ${NODES} WITH (HOLDLOCK) AS tgt
           USING (SELECT @p1 AS kind, @p2 AS label, @p3 AS properties, @p4 AS agent_id) AS src
             ON tgt.kind = src.kind AND tgt.label = src.label
           WHEN MATCHED THEN UPDATE SET properties = src.properties, status = 'active', updated_at = SYSUTCDATETIME()
           WHEN NOT MATCHED THEN INSERT (node_id, kind, label, properties, status, agent_id, created_at, updated_at)
             VALUES (NEWID(), src.kind, src.label, src.properties, 'active', src.agent_id, SYSUTCDATETIME(), SYSUTCDATETIME())
           OUTPUT INSERTED.node_id, INSERTED.kind, INSERTED.label, INSERTED.properties, INSERTED.status, INSERTED.created_at, INSERTED.updated_at;`,
          [kind, label, JSON.stringify(properties), agentId]
        ));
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
        // Both nodes must exist: enforced by FK_kg_edges_from/to (155_knowledge_graph.sql).
        const res = await withTxn((c) => c.query(
          `MERGE ${EDGES} WITH (HOLDLOCK) AS tgt
           USING (SELECT CAST(@p1 AS UNIQUEIDENTIFIER) AS from_node, CAST(@p2 AS UNIQUEIDENTIFIER) AS to_node, @p3 AS rel_type, CAST(@p4 AS FLOAT) AS weight, @p5 AS properties, @p6 AS agent_id) AS src
             ON tgt.from_node = src.from_node AND tgt.to_node = src.to_node AND tgt.rel_type = src.rel_type
           WHEN MATCHED THEN UPDATE SET weight = src.weight, properties = src.properties
           WHEN NOT MATCHED THEN INSERT (edge_id, from_node, to_node, rel_type, weight, properties, agent_id, created_at)
             VALUES (NEWID(), src.from_node, src.to_node, src.rel_type, src.weight, src.properties, src.agent_id, SYSUTCDATETIME())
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
        if (nodeId) res = await runReadOnly(`SELECT TOP (1) * FROM ${NODES} WHERE node_id = @p1`, [nodeId]);
        else if (kind && label) res = await runReadOnly(`SELECT TOP (1) * FROM ${NODES} WHERE kind = @p1 AND label = @p2`, [kind, label]);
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
        if (kind) { params.push(kind); where.push(`kind = @p${params.length}`); }
        if (labelPrefix) {
          // LIKE prefix match; escape LIKE metacharacters so the prefix is literal
          // (PostgreSQL LIKE treated % and _ in the prefix as wildcards too, but '[' is
          // only special in T-SQL, so it is escaped to keep the former behaviour).
          params.push(`${labelPrefix.replace(/\[/g, '[[]')}%`); where.push(`label LIKE @p${params.length}`);
        }
        // jsonb @> containment: top-level scalars are matched exactly in SQL via
        // OPENJSON (type + value, binary collation); nested objects/arrays are
        // narrowed by key + JSON type in SQL and then checked with jsonContains().
        let nested: Record<string, unknown> | undefined;
        if (propertyContains && Object.keys(propertyContains).length > 0) {
          for (const [k, v] of Object.entries(propertyContains)) {
            params.push(k); const kp = `@p${params.length}`;
            let cond: string;
            if (v === null) cond = 'j.[type] = 0';
            else if (typeof v === 'string') { params.push(v); cond = `j.[type] = 1 AND j.[value] ${BIN} = @p${params.length}`; }
            else if (typeof v === 'number') { params.push(v); cond = `j.[type] = 2 AND TRY_CONVERT(FLOAT, j.[value]) = CAST(@p${params.length} AS FLOAT)`; }
            else if (typeof v === 'boolean') { cond = `j.[type] = 3 AND j.[value] = '${v ? 'true' : 'false'}'`; }
            else { cond = `j.[type] = ${Array.isArray(v) ? 4 : 5}`; nested = { ...(nested ?? {}), [k]: v }; }
            where.push(`EXISTS (SELECT 1 FROM OPENJSON(properties) j WHERE j.[key] ${BIN} = ${kp} AND ${cond})`);
          }
        }
        // With nested criteria the final match is decided in-process, so the row cap is applied after filtering.
        const top = nested ? '' : (params.push(limit), `TOP (@p${params.length}) `);
        const res = await runReadOnly(`SELECT ${top}node_id, kind, label, properties, created_at FROM ${NODES} WHERE ${where.join(' AND ')} ORDER BY updated_at DESC`, params);
        const nodes = nested ? res.rows.filter((r) => jsonContains(r['properties'], nested)).slice(0, limit) : res.rows;
        return { correlationId: corrId, nodes, count: nodes.length };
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
        if (relType) { params.push(relType); relFilter = `AND e.rel_type = @p${params.length}`; }
        const dirClause = direction === 'out' ? 'e.from_node = @p1' : direction === 'in' ? 'e.to_node = @p1' : '(e.from_node = @p1 OR e.to_node = @p1)';
        params.push(limit);
        const res = await runReadOnly(
          `SELECT TOP (@p${params.length}) e.edge_id, e.from_node, e.to_node, e.rel_type, e.weight,
                  n.node_id AS neighbor_id, n.kind AS neighbor_kind, n.label AS neighbor_label
           FROM ${EDGES} e
           JOIN ${NODES} n ON n.node_id = CASE WHEN e.from_node = @p1 THEN e.to_node ELSE e.from_node END
           WHERE ${dirClause} ${relFilter} AND n.status = 'active'
           ORDER BY e.weight DESC`,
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
        if (relType) { params.push(relType); relFilter = `AND e.rel_type = @p${params.length}`; }
        params.push(limit);
        // Recursive CTE; the materialised path (/id/id/.../) replaces uuid[] for
        // cycle safety and MAXRECURSION matches the tool's HARD_MAX_DEPTH ceiling.
        const res = await runReadOnly(
          `WITH walk AS (
             SELECT n.node_id, n.kind, n.label, 0 AS depth,
                    CAST(N'/' + CONVERT(NVARCHAR(36), n.node_id) + N'/' AS NVARCHAR(MAX)) AS path
             FROM ${NODES} n WHERE n.node_id = @p1
             UNION ALL
             SELECT n2.node_id, n2.kind, n2.label, w.depth + 1,
                    CAST(w.path + CONVERT(NVARCHAR(36), n2.node_id) + N'/' AS NVARCHAR(MAX))
             FROM walk w
             JOIN ${EDGES} e ON e.from_node = w.node_id ${relFilter}
             JOIN ${NODES} n2 ON n2.node_id = e.to_node AND n2.status = 'active'
             WHERE w.depth < @p2 AND CHARINDEX(N'/' + CONVERT(NVARCHAR(36), n2.node_id) + N'/', w.path) = 0
           )
           SELECT TOP (@p${params.length}) node_id, kind, label, depth, path FROM walk ORDER BY depth, label
           OPTION (MAXRECURSION ${MAX_RECURSION})`,
          params
        );
        const reached = res.rows.map((r: Row) => ({ ...r, path: pathToArray(r['path']) }));
        return { correlationId: corrId, startNode, maxDepth, reached, count: res.rowCount };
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
        if (relType) { params.push(relType); relFilter = `AND e.rel_type = @p${params.length}`; }
        const res = await runReadOnly(
          `WITH walk AS (
             SELECT CAST(@p1 AS UNIQUEIDENTIFIER) AS node_id, 0 AS depth,
                    CAST(N'/' + CONVERT(NVARCHAR(36), CAST(@p1 AS UNIQUEIDENTIFIER)) + N'/' AS NVARCHAR(MAX)) AS path
             UNION ALL
             SELECT e.to_node, w.depth + 1, CAST(w.path + CONVERT(NVARCHAR(36), e.to_node) + N'/' AS NVARCHAR(MAX))
             FROM walk w
             JOIN ${EDGES} e ON e.from_node = w.node_id ${relFilter}
             WHERE w.depth < @p3 AND CHARINDEX(N'/' + CONVERT(NVARCHAR(36), e.to_node) + N'/', w.path) = 0 AND w.node_id <> CAST(@p2 AS UNIQUEIDENTIFIER)
           )
           SELECT TOP (1) path, depth FROM walk WHERE node_id = CAST(@p2 AS UNIQUEIDENTIFIER) ORDER BY depth ASC
           OPTION (MAXRECURSION ${MAX_RECURSION})`,
          params
        );
        return { correlationId: corrId, found: res.rowCount > 0, path: pathToArray(res.rows[0]?.['path']), hops: res.rows[0]?.['depth'] ?? null };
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
        const res = await withTxn((c) => c.query(`UPDATE ${NODES} SET status = 'archived', updated_at = SYSUTCDATETIME() OUTPUT INSERTED.node_id, INSERTED.status WHERE node_id = @p1 AND status = 'active';`, [nodeId]));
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
        const nodes = await runReadOnly(`SELECT kind, status, COUNT(*) AS [count] FROM ${NODES} GROUP BY kind, status ORDER BY kind, status`, []);
        const edges = await runReadOnly(`SELECT rel_type, COUNT(*) AS [count] FROM ${EDGES} GROUP BY rel_type ORDER BY [count] DESC`, []);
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

export const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Knowledge Graph Azure SQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  try { await db.ping(); readyzCache = { ts: Date.now() }; return res.status(200).json({ status: 'ready', service: SERVICE_NAME }); }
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

// Only start transports when executed directly (not when imported by unit tests).
if (require.main === module) main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
