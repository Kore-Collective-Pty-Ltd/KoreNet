"use strict";
/**
 * KoreNet MCP PostgreSQL Server
 *
 * Read-only PostgreSQL access: schema discovery and parameterized SELECT
 * queries. No DDL, DML, or stored-procedure execution. Every query runs inside
 * a `READ ONLY` transaction with a statement timeout, so writes are rejected at
 * both the validation layer and the database layer (defence in depth).
 *
 * Auth: Microsoft Entra Workload Identity (DefaultAzureCredential) against
 * Azure Database for PostgreSQL, or an explicit connection string. No embedded
 * passwords.
 */
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
const identity_1 = require("@azure/identity");
const service_bus_1 = require("@azure/service-bus");
const mcp_js_1 = require("@modelcontextprotocol/sdk/server/mcp.js");
const stdio_js_1 = require("@modelcontextprotocol/sdk/server/stdio.js");
const streamableHttp_js_1 = require("@modelcontextprotocol/sdk/server/streamableHttp.js");
const express_1 = __importDefault(require("express"));
const pg_1 = require("pg");
const uuid_1 = require("uuid");
const zod_1 = require("zod");
const SERVICE_NAME = 'mcp-postgres-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const PG_CONNECTION_STRING = process.env['POSTGRES_CONNECTION_STRING'] ??
    process.env['PG_CONNECTION_STRING'] ??
    process.env['DATABASE_URL'];
const PG_HOST = process.env['PGHOST'];
const PG_PORT = parseInt(process.env['PGPORT'] ?? '5432', 10);
const PG_DATABASE = process.env['PGDATABASE'];
const PG_USER = process.env['PGUSER'];
// Entra token audience for Azure Database for PostgreSQL flexible server.
const PG_AAD_SCOPE = process.env['POSTGRES_AAD_SCOPE'] ?? 'https://ossrdbms-aad.database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['POSTGRES_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['POSTGRES_POOL_MAX'] ?? '5', 10);
const DEFAULT_MAX_ROWS = 100;
const HARD_MAX_ROWS = 1000;
const credential = new identity_1.DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new service_bus_1.ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;
function log(correlationId, severity, message, data) {
    process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}
async function routeError(correlationId, errorCode, message, context) {
    log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
    if (!serviceBusClient)
        return;
    const sender = serviceBusClient.createSender(ERROR_TOPIC);
    try {
        await sender.sendMessages({
            body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
            contentType: 'application/json',
            correlationId,
            applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
        });
    }
    catch (err) {
        log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
    }
    finally {
        // Never let sender teardown throw out of routeError: a throw here would
        // propagate out of the tool handler's catch (which awaits routeError
        // before returning), turning a reportable failure into an opaque
        // "cancelled" tool call that hides the real message.
        try {
            await sender.close();
        }
        catch {
            /* best-effort teardown */
        }
    }
}
// ---------------------------------------------------------------------------
// PostgreSQL connectivity (Workload Identity or connection string)
// ---------------------------------------------------------------------------
let pool;
function poolConfigured() {
    return Boolean(PG_CONNECTION_STRING || (PG_HOST && PG_DATABASE && PG_USER));
}
async function getPool() {
    if (pool)
        return pool;
    if (!poolConfigured()) {
        throw new Error('PostgreSQL is not configured: set POSTGRES_CONNECTION_STRING or PGHOST/PGDATABASE/PGUSER for Workload Identity');
    }
    const base = {
        max: POOL_MAX,
        statement_timeout: STATEMENT_TIMEOUT_MS,
        idle_in_transaction_session_timeout: STATEMENT_TIMEOUT_MS,
        application_name: SERVICE_NAME,
    };
    if (PG_CONNECTION_STRING) {
        pool = new pg_1.Pool({ ...base, connectionString: PG_CONNECTION_STRING });
    }
    else {
        // Workload Identity: acquire a fresh Entra token per connection for the password.
        pool = new pg_1.Pool({
            ...base,
            host: PG_HOST,
            port: PG_PORT,
            database: PG_DATABASE,
            user: PG_USER,
            ssl: { rejectUnauthorized: true },
            password: async () => {
                const token = await credential.getToken(PG_AAD_SCOPE);
                if (!token?.token)
                    throw new Error(`Failed to acquire Entra token for scope ${PG_AAD_SCOPE}`);
                return token.token;
            },
        });
    }
    pool.on('error', (err) => {
        void routeError((0, uuid_1.v4)(), 'POSTGRES_POOL_ERROR', `Idle client error: ${err.message}`);
    });
    return pool;
}
const FORBIDDEN_SQL = /\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|COMMENT|CALL|DO|COPY|VACUUM|ANALYZE|REINDEX|REFRESH|LOCK|SET|RESET|PREPARE|EXECUTE|DEALLOCATE|LISTEN|NOTIFY|SECURITY|FUNCTION|PROCEDURE)\b/i;
function assertReadOnlySql(sql) {
    const trimmed = sql.trim().replace(/;\s*$/, '');
    if (!trimmed)
        throw new Error('sql is required');
    // Reject statement batching (only a single trailing semicolon is stripped above).
    if (trimmed.includes(';'))
        throw new Error('Only a single statement is permitted (no semicolons)');
    const head = trimmed.replace(/^\(+/, '').trimStart().slice(0, 6).toUpperCase();
    if (!(head.startsWith('SELECT') || head.startsWith('WITH'))) {
        throw new Error('Only SELECT / WITH read queries are permitted');
    }
    if (FORBIDDEN_SQL.test(trimmed)) {
        throw new Error('Query contains a forbidden write/DDL keyword; this server is read-only');
    }
    return trimmed;
}
async function runReadOnly(sql, params, maxRows) {
    const client = await (await getPool()).connect();
    try {
        await client.query('BEGIN TRANSACTION READ ONLY');
        // NOTE: Postgres does not accept bind parameters in a SET statement
        // ("syntax error at or near $1"). set_config(setting, value, is_local)
        // is the parameterizable equivalent; is_local=true == SET LOCAL.
        await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
        const result = await client.query({ text: sql, values: params });
        const truncated = result.rows.length > maxRows;
        const rows = truncated ? result.rows.slice(0, maxRows) : result.rows;
        const fields = result.fields.map((f) => f.name);
        return { rows, rowCount: rows.length, fields, truncated };
    }
    finally {
        try {
            await client.query('ROLLBACK');
        }
        catch {
            /* connection already gone */
        }
        client.release();
    }
}
/**
 * Unwrap an error into its human-readable message plus the full inner-exception
 * (cause) chain and any Postgres / Node system error fields. This is what lets
 * the MCP caller see the REAL failure (e.g. ECONNREFUSED, 28P01 invalid
 * password, 42P01 undefined table) instead of an opaque top-level message.
 */
function describeError(err) {
    const detail = {};
    const parts = [];
    const PG_FIELDS = [
        'code', 'detail', 'hint', 'severity', 'schema', 'table', 'column',
        'constraint', 'dataType', 'routine', 'position', 'internalQuery', 'where',
        'errno', 'syscall', 'address', 'port',
    ];
    let current = err;
    let depth = 0;
    while (current != null && depth < 6) {
        if (current instanceof Error) {
            if (current.message)
                parts.push(current.message);
            for (const key of PG_FIELDS) {
                const v = current[key];
                if (v !== undefined && v !== null && v !== '') {
                    detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v;
                }
            }
            current = current.cause;
        }
        else {
            parts.push(String(current));
            current = undefined;
        }
        depth += 1;
    }
    return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}
async function pgTool(tool, correlationId, op, context) {
    try {
        const data = await op();
        log(correlationId, 'LOW', tool, context);
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
    }
    catch (err) {
        const { message, detail } = describeError(err);
        const stack = err instanceof Error && err.stack ? err.stack.split('\n').slice(0, 8).join('\n') : undefined;
        await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail });
        // Return the failure as a NORMAL (non-isError) text result. VS Code's MCP
        // client renders isError results as an opaque "cancelled" tool call and
        // hides the content, so the caller never sees why it failed. A plain text
        // result with an explicit failure prefix guarantees the REAL message,
        // Postgres error fields (cause chain) and stack are surfaced to the caller.
        const payload = {
            error: `${tool} failed`,
            correlationId,
            message,
            ...(Object.keys(detail).length ? { detail } : {}),
            ...(stack ? { stack } : {}),
        };
        return {
            content: [
                {
                    type: 'text',
                    text: `TOOL FAILED (${tool}): ${message}\n\n` + JSON.stringify(payload, null, 2),
                },
            ],
        };
    }
}
// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------
function createMcpServer() {
    const mcpServer = new mcp_js_1.McpServer({ name: SERVICE_NAME, version: '1.0.0' });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('postgres.query', 'Run a read-only parameterized SELECT/WITH query. No DDL/DML/stored-procedures. READ-ONLY.', {
        sql: zod_1.z.string().min(1),
        params: zod_1.z.array(zod_1.z.union([zod_1.z.string(), zod_1.z.number(), zod_1.z.boolean(), zod_1.z.null()])).optional(),
        maxRows: zod_1.z.number().int().min(1).max(HARD_MAX_ROWS).default(DEFAULT_MAX_ROWS),
        correlationId: zod_1.z.string().uuid().optional(),
    }, async ({ sql, params, maxRows, correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return pgTool('postgres.query', corrId, async () => {
            const safeSql = assertReadOnlySql(sql);
            const result = await runReadOnly(safeSql, params ?? [], maxRows);
            return { correlationId: corrId, ...result };
        }, { maxRows });
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('postgres.listSchemas', 'List non-system schemas in the database. READ-ONLY.', { correlationId: zod_1.z.string().uuid().optional() }, async ({ correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return pgTool('postgres.listSchemas', corrId, async () => {
            const result = await runReadOnly(`SELECT schema_name FROM information_schema.schemata
           WHERE schema_name NOT IN ('pg_catalog', 'information_schema')
             AND schema_name NOT LIKE 'pg_%'
           ORDER BY schema_name`, [], HARD_MAX_ROWS);
            return { correlationId: corrId, schemas: result.rows.map((r) => r['schema_name']) };
        });
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('postgres.listTables', 'List tables and views within a schema. READ-ONLY.', { schema: zod_1.z.string().min(1).default('public'), correlationId: zod_1.z.string().uuid().optional() }, async ({ schema, correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return pgTool('postgres.listTables', corrId, async () => {
            const result = await runReadOnly(`SELECT table_name, table_type FROM information_schema.tables
           WHERE table_schema = $1
           ORDER BY table_name`, [schema], HARD_MAX_ROWS);
            return { correlationId: corrId, schema, tables: result.rows };
        }, { schema });
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('postgres.describeTable', 'Describe a table: column metadata and indexes. READ-ONLY.', { schema: zod_1.z.string().min(1).default('public'), table: zod_1.z.string().min(1), correlationId: zod_1.z.string().uuid().optional() }, async ({ schema, table, correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return pgTool('postgres.describeTable', corrId, async () => {
            const columns = await runReadOnly(`SELECT column_name, data_type, is_nullable, column_default, character_maximum_length
           FROM information_schema.columns
           WHERE table_schema = $1 AND table_name = $2
           ORDER BY ordinal_position`, [schema, table], HARD_MAX_ROWS);
            const indexes = await runReadOnly(`SELECT indexname, indexdef FROM pg_indexes
           WHERE schemaname = $1 AND tablename = $2
           ORDER BY indexname`, [schema, table], HARD_MAX_ROWS);
            return { correlationId: corrId, schema, table, columns: columns.rows, indexes: indexes.rows };
        }, { schema, table });
    });
    return mcpServer;
}
// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------
function isInitializeRequestBody(body) {
    if (Array.isArray(body))
        return body.some(isInitializeRequestBody);
    if (body === null || typeof body !== 'object')
        return false;
    return body.method === 'initialize';
}
async function handleMcpHttpRequest(sessions, req, res) {
    const sessionId = req.header('mcp-session-id');
    let session;
    if (sessionId) {
        session = sessions.get(sessionId);
        if (!session) {
            res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
            return;
        }
    }
    else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
        const server = createMcpServer();
        const transport = new streamableHttp_js_1.StreamableHTTPServerTransport({
            sessionIdGenerator: () => (0, uuid_1.v4)(),
            onsessioninitialized: (newSessionId) => {
                sessions.set(newSessionId, { server, transport });
            },
            onsessionclosed: (closedSessionId) => {
                sessions.delete(closedSessionId);
            },
        });
        transport.onclose = () => {
            if (transport.sessionId)
                sessions.delete(transport.sessionId);
        };
        session = { server, transport };
        try {
            await server.connect(transport);
        }
        catch {
            sessions.delete(transport.sessionId ?? '');
            await transport.close().catch(() => undefined);
            res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null });
            return;
        }
    }
    else {
        res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
        return;
    }
    await session.transport.handleRequest(req, res, req.body);
}
const app = (0, express_1.default)();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, postgresConfigured: poolConfigured(), timestamp: new Date().toISOString() }));
// Deep readiness: confirm config AND a live `SELECT 1`. A positive result is
// cached for READYZ_CACHE_MS to avoid flapping on transient blips; failures are
// never cached (fail-closed).
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache;
app.get('/readyz', async (_req, res) => {
    if (!poolConfigured())
        return res.status(503).json({ status: 'not ready', reason: 'PostgreSQL connection not configured' });
    if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
        return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
    }
    try {
        const p = await getPool();
        await p.query('SELECT 1');
        readyzCache = { ts: Date.now() };
        return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
    }
    catch (err) {
        readyzCache = undefined;
        return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err) });
    }
});
async function main() {
    const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
    if (httpEnabled) {
        app.use(express_1.default.json());
        const sessions = new Map();
        app.all('/mcp', async (req, res, next) => {
            try {
                await handleMcpHttpRequest(sessions, req, res);
            }
            catch (err) {
                next(err);
            }
        });
    }
    else {
        const server = createMcpServer();
        await server.connect(new stdio_js_1.StdioServerTransport());
    }
    app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
    log('startup', 'LOW', `${SERVICE_NAME} started`);
}
main().catch((err) => {
    log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
    process.exit(1);
});
//# sourceMappingURL=index.js.map