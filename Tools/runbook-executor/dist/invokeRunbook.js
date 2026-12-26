"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.safeJson = safeJson;
exports.errorDetail = errorDetail;
exports.buildErrorChain = buildErrorChain;
exports.formatErrorReport = formatErrorReport;
exports.throwIfRunbookToolError = throwIfRunbookToolError;
exports.loadApprovalEnvelopeFile = loadApprovalEnvelopeFile;
const index_js_1 = require("@modelcontextprotocol/sdk/client/index.js");
const streamableHttp_js_1 = require("@modelcontextprotocol/sdk/client/streamableHttp.js");
const node_fs_1 = __importDefault(require("node:fs"));
class RunbookToolError extends Error {
    code = 'RUNBOOK_TOOL_ERROR';
    body;
    constructor(message, body) {
        super(message, { cause: body });
        this.name = 'RunbookToolError';
        this.body = body;
    }
}
const DEFAULT_PRODUCTION_ENDPOINT = 'https://mcp-runbook-executor.korenet.cloud/mcp';
const DEFAULT_LOCAL_ENDPOINT = 'http://localhost:9094/mcp';
function isTransientSessionError(error) {
    const message = error instanceof Error ? error.message : String(error);
    return /Session not found|streamable http error/i.test(message);
}
function errorMessage(error) {
    return error instanceof Error ? error.message : String(error);
}
function safeJson(value) {
    if (value === undefined)
        return undefined;
    try {
        return JSON.stringify(value);
    }
    catch {
        return String(value);
    }
}
function errorDetail(error) {
    if (!(error instanceof Error)) {
        const serialized = safeJson(error) ?? String(error);
        const message = error && typeof error === 'object' && 'message' in error &&
            typeof error.message === 'string'
            ? error.message
            : serialized;
        return { name: error === null ? 'null' : typeof error, message, body: serialized.slice(0, 3000) };
    }
    const detailed = error;
    const detail = { name: error.name, message: error.message };
    if (detailed.code !== undefined)
        detail['code'] = detailed.code;
    if (detailed.status !== undefined)
        detail['status'] = detailed.status;
    if (detailed.statusCode !== undefined)
        detail['statusCode'] = detailed.statusCode;
    const response = safeJson(detailed.response);
    if (response !== undefined)
        detail['response'] = response.slice(0, 3000);
    const body = safeJson(detailed.body);
    if (body !== undefined)
        detail['body'] = body.slice(0, 3000);
    return detail;
}
function buildErrorChain(error) {
    const chain = [];
    const seen = new Set();
    let current = error;
    for (let depth = 0; depth < 12; depth += 1) {
        if (current === undefined || current === null || seen.has(current))
            break;
        seen.add(current);
        chain.push(errorDetail(current));
        current = current instanceof Error ? current.cause : undefined;
    }
    return chain;
}
function formatErrorReport(error) {
    const chain = buildErrorChain(error);
    return JSON.stringify({
        status: 'ERROR',
        error: chain[0] ?? { message: errorMessage(error) },
        innerExceptionChain: chain.slice(1),
    }, null, 2);
}
function parseJsonIfPossible(raw) {
    try {
        return JSON.parse(raw);
    }
    catch {
        return raw;
    }
}
function firstTextContent(result) {
    const content = Array.isArray(result.content) ? result.content : [];
    for (const entry of content) {
        const candidate = entry;
        if (candidate?.type === 'text' && typeof candidate.text === 'string')
            return candidate.text;
    }
    return undefined;
}
function throwIfRunbookToolError(result) {
    const toolResult = result;
    if (toolResult?.isError !== true)
        return;
    const rawText = firstTextContent(toolResult);
    const body = rawText ? parseJsonIfPossible(rawText) : result;
    const message = body && typeof body === 'object' && 'message' in body &&
        typeof body.message === 'string'
        ? body.message
        : rawText || 'runbooks_execute returned an MCP error result';
    throw new RunbookToolError(message, body);
}
function loadApprovalEnvelopeFile(filePath) {
    const parsed = JSON.parse(node_fs_1.default.readFileSync(filePath, 'utf8'));
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error('approval envelope file must contain a JSON object');
    }
    const envelope = parsed;
    if (envelope.version !== 1 || envelope.algorithm !== 'RS256' ||
        typeof envelope.runbookId !== 'string' || typeof envelope.correlationId !== 'string' ||
        typeof envelope.signature !== 'string' || envelope.signature.length === 0) {
        throw new Error('approval envelope file is missing required signed-envelope fields');
    }
    return envelope;
}
function parseArgs(argv) {
    const args = new Map();
    const positionals = [];
    for (let index = 0; index < argv.length; index += 1) {
        const token = argv[index];
        if (!token.startsWith('--')) {
            positionals.push(token);
            continue;
        }
        const key = token.slice(2);
        const value = argv[index + 1];
        if (!value || value.startsWith('--'))
            throw new Error(`Missing value for --${key}`);
        args.set(key, value);
        index += 1;
    }
    const endpoint = args.get('endpoint') ?? positionals[0] ??
        process.env['RUNBOOK_MCP_PRODUCTION_ENDPOINT'] ?? process.env['RUNBOOK_MCP_ENDPOINT'] ??
        DEFAULT_PRODUCTION_ENDPOINT;
    // Localhost is NEVER an automatic production fallback. It is used only when
    // explicitly provided (--fallback-endpoint / RUNBOOK_MCP_FALLBACK_ENDPOINT) or
    // when a developer opts in via RUNBOOK_ALLOW_LOCAL_FALLBACK=true after
    // port-forwarding the executor locally. In production (no opt-in) there is no
    // localhost fallback.
    const explicitFallback = args.get('fallback-endpoint') ?? process.env['RUNBOOK_MCP_FALLBACK_ENDPOINT'];
    const allowLocalDevFallback = process.env['RUNBOOK_ALLOW_LOCAL_FALLBACK'] === 'true';
    const fallbackEndpoint = explicitFallback ?? (allowLocalDevFallback ? DEFAULT_LOCAL_ENDPOINT : undefined);
    const runbookId = args.get('runbook-id') ?? positionals[1];
    if (!runbookId)
        throw new Error('Missing required --runbook-id');
    const envelopeFile = args.get('approval-envelope-file');
    if (!envelopeFile)
        throw new Error('Missing required --approval-envelope-file');
    const approvalEnvelope = loadApprovalEnvelopeFile(envelopeFile);
    if (approvalEnvelope.runbookId !== runbookId) {
        throw new Error('approval envelope runbookId does not match --runbook-id');
    }
    const correlationId = args.get('correlation-id') ?? approvalEnvelope.correlationId;
    if (approvalEnvelope.correlationId !== correlationId) {
        throw new Error('approval envelope correlationId does not match --correlation-id');
    }
    const checkerEnvelopeFile = args.get('checker-approval-envelope-file');
    let checkerApprovalEnvelope;
    if (checkerEnvelopeFile) {
        checkerApprovalEnvelope = loadApprovalEnvelopeFile(checkerEnvelopeFile);
        if (checkerApprovalEnvelope.runbookId !== runbookId) {
            throw new Error('checker approval envelope runbookId does not match --runbook-id');
        }
        if (checkerApprovalEnvelope.correlationId !== correlationId) {
            throw new Error('checker approval envelope correlationId does not match --correlation-id');
        }
        if (checkerApprovalEnvelope.authorityId === approvalEnvelope.authorityId) {
            throw new Error('checker approval envelope must be signed by a different authority than the maker envelope');
        }
    }
    const confirmationPhrase = args.get('confirmation-phrase') ?? positionals[2] ??
        `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
    const severityArg = (args.get('severity') ?? positionals[5] ?? 'HIGH').toUpperCase();
    if (!['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].includes(severityArg)) {
        throw new Error(`Invalid --severity: ${severityArg}`);
    }
    const parametersFile = args.get('parameters-file');
    const parametersRaw = parametersFile !== undefined
        ? node_fs_1.default.readFileSync(parametersFile, 'utf8')
        : (args.get('parameters-json') ?? positionals[4] ?? '{}');
    const parsedParameters = JSON.parse(parametersRaw);
    if (!parsedParameters || typeof parsedParameters !== 'object' || Array.isArray(parsedParameters)) {
        throw new Error('parameters must be a JSON object');
    }
    return {
        endpoint,
        fallbackEndpoint,
        runbookId,
        confirmationPhrase,
        correlationId,
        severity: severityArg,
        parameters: parsedParameters,
        approvalEnvelope,
        checkerApprovalEnvelope,
    };
}
async function invokeRunbookOnce(cli, endpoint) {
    const client = new index_js_1.Client({ name: 'runbook-invoker', version: '1.1.0' });
    const transport = new streamableHttp_js_1.StreamableHTTPClientTransport(new URL(endpoint));
    await client.connect(transport);
    try {
        const tools = await client.listTools();
        if (!tools.tools.some((tool) => tool.name === 'runbooks_execute')) {
            throw new Error('runbooks_execute tool is not exposed by the target MCP endpoint');
        }
        const result = await client.callTool({
            name: 'runbooks_execute',
            arguments: {
                runbookId: cli.runbookId,
                parameters: cli.parameters,
                confirmationPhrase: cli.confirmationPhrase,
                correlationId: cli.correlationId,
                severity: cli.severity,
                approvalEnvelope: cli.approvalEnvelope,
                ...(cli.checkerApprovalEnvelope ? { checkerApprovalEnvelope: cli.checkerApprovalEnvelope } : {}),
            },
        });
        throwIfRunbookToolError(result);
        return { endpoint, runbookId: cli.runbookId, correlationId: cli.correlationId, result };
    }
    finally {
        await transport.close();
    }
}
async function main() {
    const cli = parseArgs(process.argv.slice(2));
    const endpoints = [cli.endpoint, cli.fallbackEndpoint].filter((value, index, values) => Boolean(value) && values.indexOf(value) === index);
    let lastError;
    for (let index = 0; index < endpoints.length; index += 1) {
        const endpoint = endpoints[index];
        try {
            const output = await invokeRunbookOnce(cli, endpoint);
            process.stdout.write(`${JSON.stringify(output, null, 2)}\n`);
            return;
        }
        catch (error) {
            lastError = error;
            if (index === 0 && isTransientSessionError(error)) {
                try {
                    const output = await invokeRunbookOnce(cli, endpoint);
                    process.stdout.write(`${JSON.stringify(output, null, 2)}\n`);
                    return;
                }
                catch (retryError) {
                    lastError = retryError;
                }
            }
        }
    }
    throw lastError;
}
if (require.main === module) {
    main().catch((error) => {
        process.stderr.write(`[invokeRunbook] failed.\n${formatErrorReport(error)}\n`);
        process.exit(1);
    });
}
//# sourceMappingURL=invokeRunbook.js.map