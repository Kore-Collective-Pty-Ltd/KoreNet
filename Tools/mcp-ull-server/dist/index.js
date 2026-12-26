"use strict";
/**
 * KoreNet MCP ULL Server
 *
 * Universal Liquidity Ledger observability. No deployment, banking integration,
 * validator deployment, CBDC issuance, or other state-changing calls are exposed.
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
const uuid_1 = require("uuid");
const zod_1 = require("zod");
const toolFailureResult_js_1 = require("./toolFailureResult.js");
const node_https_1 = __importDefault(require("node:https"));
const node_fs_1 = __importDefault(require("node:fs"));
const SERVICE_NAME = 'mcp-ull-server';
const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? `${KORENET_API_BASE_URL}/.default`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-settlement-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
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
            body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'settlement' }, context },
            contentType: 'application/json',
            correlationId,
            applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
        });
    }
    catch (err) {
        log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
    }
    finally {
        await sender.close();
    }
}
const CLIENT_CERT_FILE = process.env['KORENET_CLIENT_CERT_FILE'];
const CLIENT_KEY_FILE = process.env['KORENET_CLIENT_KEY_FILE'];
const CA_FILE = process.env['KORENET_CA_FILE'];
let mtlsAgent;
if (CLIENT_CERT_FILE && CLIENT_KEY_FILE) {
    try {
        mtlsAgent = new node_https_1.default.Agent({
            cert: node_fs_1.default.readFileSync(CLIENT_CERT_FILE),
            key: node_fs_1.default.readFileSync(CLIENT_KEY_FILE),
            ...(CA_FILE ? { ca: node_fs_1.default.readFileSync(CA_FILE) } : {}),
        });
        log('startup', 'LOW', 'mTLS client certificate loaded for outbound KoreNet API calls', { certFile: CLIENT_CERT_FILE });
    }
    catch (err) {
        log('startup', 'CRITICAL', `Failed to load mTLS client certificate: ${err instanceof Error ? err.message : String(err)}`);
    }
}
function korenetRequest(path, correlationId, token) {
    return new Promise((resolve, reject) => {
        const url = new URL(`${KORENET_API_BASE_URL}${path}`);
        const req = node_https_1.default.request({
            hostname: url.hostname,
            port: url.port ? Number(url.port) : 443,
            path: `${url.pathname}${url.search}`,
            method: 'GET',
            agent: mtlsAgent,
            headers: { Authorization: `Bearer ${token}`, 'x-correlation-id': correlationId, Accept: 'application/json' },
        }, (res) => {
            let data = '';
            res.setEncoding('utf8');
            res.on('data', (chunk) => { data += chunk; });
            res.on('end', () => resolve({ status: res.statusCode ?? 0, body: data }));
        });
        req.on('error', reject);
        req.end();
    });
}
const KORENET_API_BEARER = process.env['KORENET_API_BEARER'];
async function korenetGet(path, correlationId) {
    if (!KORENET_API_BASE_URL)
        throw new Error('KORENET_API_BASE_URL env var is required');
    const token = KORENET_API_BEARER ?? (await credential.getToken(KORENET_API_SCOPE))?.token;
    if (!token)
        throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
    const response = await korenetRequest(path, correlationId, token);
    if (response.status < 200 || response.status >= 300)
        throw new Error(`KoreNet API error ${response.status} for ${path}: ${response.body}`);
    return JSON.parse(response.body);
}
async function readTool(tool, path, correlationId, context) {
    try {
        const data = await korenetGet(path, correlationId);
        log(correlationId, 'LOW', tool, context);
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
    }
    catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
        return (0, toolFailureResult_js_1.createToolFailureResult)(tool, correlationId, { context }, err);
    }
}
function createMcpServer() {
    const mcpServer = new mcp_js_1.McpServer({ name: SERVICE_NAME, version: '1.0.0' });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('ull_getSystemStatus', 'Read Universal Liquidity Ledger system status. READ-ONLY.', { correlationId: zod_1.z.string().uuid().optional() }, async ({ correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return readTool('ull.getSystemStatus', '/api/UniversalLiquidityLedger/status', corrId);
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('ull_getLiquiditySnapshot', 'Read global liquidity snapshot at an optional timestamp. READ-ONLY.', { timestamp: zod_1.z.string().datetime().optional(), correlationId: zod_1.z.string().uuid().optional() }, async ({ timestamp, correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        const params = new URLSearchParams();
        if (timestamp)
            params.set('timestamp', timestamp);
        const query = params.toString();
        return readTool('ull.getLiquiditySnapshot', `/api/UniversalLiquidityLedger/liquidity/snapshot${query ? `?${query}` : ''}`, corrId, { timestamp });
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('ull_validateCompliance', 'Read ULL compliance validation state. READ-ONLY.', { correlationId: zod_1.z.string().uuid().optional() }, async ({ correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return readTool('ull.validateCompliance', '/api/UniversalLiquidityLedger/compliance/validate', corrId);
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('ull_getValidatorNetworkStatus', 'Read ULL validator network status. READ-ONLY.', { correlationId: zod_1.z.string().uuid().optional() }, async ({ correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return readTool('ull.getValidatorNetworkStatus', '/api/UniversalLiquidityLedger/validators/status', corrId);
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('ull_getMetrics', 'Read Universal Liquidity Ledger metrics. READ-ONLY.', { correlationId: zod_1.z.string().uuid().optional() }, async ({ correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        return readTool('ull.getMetrics', '/api/UniversalLiquidityLedger/metrics', corrId);
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('ull_getRuntimeEndpoint', 'Read ULL health/readiness/cross-integration endpoints. READ-ONLY.', { endpoint: zod_1.z.enum(['health', 'readiness', 'crossIntegrationStatus']), correlationId: zod_1.z.string().uuid().optional() }, async ({ endpoint, correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        const paths = {
            health: '/api/UniversalLiquidityLedger/health',
            readiness: '/api/UniversalLiquidityLedger/readiness',
            crossIntegrationStatus: '/api/UniversalLiquidityLedger/cross-integration/status',
        };
        return readTool('ull.getRuntimeEndpoint', paths[endpoint], corrId, { endpoint });
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('ull_proposeRunbook', 'Return a gated ULL operations runbook proposal. Does not execute anything.', {
        runbookId: zod_1.z.enum(['RB-ULL-DEPLOY-001', 'RB-ULL-BANKING-INTEGRATE-001', 'RB-ULL-VALIDATOR-DEPLOY-001', 'RB-ULL-CIRCUIT-BREAKER-001']),
        parameters: zod_1.z.object({}).passthrough().default({}),
        correlationId: zod_1.z.string().uuid().optional(),
    }, async ({ runbookId, parameters, correlationId }) => {
        const corrId = correlationId ?? (0, uuid_1.v4)();
        const proposal = {
            runbookId,
            parameters,
            expectedOutcome: 'ULL operation submitted only through runbook-mcp after human confirmation',
            confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
            executionTool: 'runbooks_execute',
            note: 'This ULL MCP server is observability-only and never calls deployment, banking integration, validator, CBDC, or circuit-breaker endpoints directly.',
            correlationId: corrId,
        };
        log(corrId, 'MEDIUM', 'ull.proposeRunbook', proposal);
        return { content: [{ type: 'text', text: JSON.stringify(proposal) }] };
    });
    return mcpServer;
}
function isInitializeRequestBody(body) {
    if (Array.isArray(body)) {
        return body.some(isInitializeRequestBody);
    }
    if (body === null || typeof body !== 'object') {
        return false;
    }
    return body.method === 'initialize';
}
async function handleMcpHttpRequest(sessions, req, res) {
    const sessionId = req.header('mcp-session-id');
    const isInitialize = req.method === 'POST' && isInitializeRequestBody(req.body);
    let session;
    if (sessionId) {
        if (isInitialize) {
            res.status(400).json({
                jsonrpc: '2.0',
                error: { code: -32600, message: 'Invalid Request: initialize is only allowed without Mcp-Session-Id' },
                id: null,
            });
            return;
        }
        session = sessions.get(sessionId);
        if (!session) {
            res.status(404).json({
                jsonrpc: '2.0',
                error: { code: -32001, message: 'Session not found' },
                id: null,
            });
            return;
        }
    }
    else if (isInitialize) {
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
            if (transport.sessionId) {
                sessions.delete(transport.sessionId);
            }
        };
        session = { server, transport };
        try {
            await server.connect(transport);
        }
        catch (connectErr) {
            sessions.delete(transport.sessionId ?? '');
            await transport.close().catch(() => undefined);
            res.status(500).json({
                jsonrpc: '2.0',
                error: { code: -32603, message: 'Internal error: transport connect failed' },
                id: null,
            });
            return;
        }
    }
    else {
        res.status(400).json({
            jsonrpc: '2.0',
            error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
            id: null,
        });
        return;
    }
    try {
        await session.transport.handleRequest(req, res, req.body);
    }
    catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        if (message.includes('Already connected to a transport')) {
            res.status(400).json({
                jsonrpc: '2.0',
                error: { code: -32600, message: 'Invalid Request: session is already initialized' },
                id: null,
            });
            return;
        }
        throw err;
    }
}
const app = (0, express_1.default)();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
    if (!KORENET_API_BASE_URL)
        return res.status(503).json({ status: 'not ready', reason: 'KORENET_API_BASE_URL not set' });
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});
function ensureStreamableMcpAcceptHeader(req) {
    const rawAccept = req.headers['accept'];
    const values = Array.isArray(rawAccept)
        ? rawAccept.flatMap((value) => value.split(','))
        : typeof rawAccept === 'string'
            ? rawAccept.split(',')
            : [];
    const normalized = values
        .map((value) => value.trim().toLowerCase())
        .filter(Boolean);
    const hasJson = normalized.some((value) => value.includes('application/json'));
    const hasEventStream = normalized.some((value) => value.includes('text/event-stream'));
    if (hasJson && hasEventStream) {
        return;
    }
    const merged = Array.from(new Set([...values.map((value) => value.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
    const normalizedAccept = merged.join(', ');
    req.headers['accept'] = normalizedAccept;
    const rawHeaders = req.rawHeaders;
    let acceptPatched = false;
    for (let i = 0; i < rawHeaders.length; i += 2) {
        if (rawHeaders[i]?.toLowerCase() === 'accept') {
            rawHeaders[i + 1] = normalizedAccept;
            acceptPatched = true;
            break;
        }
    }
    if (!acceptPatched) {
        rawHeaders.push('accept', normalizedAccept);
    }
}
async function main() {
    const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
    if (httpEnabled) {
        app.use(express_1.default.json());
        const sessions = new Map();
        app.all('/mcp', async (req, res, next) => {
            try {
                ensureStreamableMcpAcceptHeader(req);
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
