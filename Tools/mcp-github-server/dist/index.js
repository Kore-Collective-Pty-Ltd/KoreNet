"use strict";
/**
 * KoreNet MCP GitHub Server
 *
 * Exposes the inbound side of the GitHub integration to KoreNet:
 *
 *   INBOUND HTTP (not an MCP tool):
 *     POST /api/github/webhook  — GitHub webhook target. Verifies the
 *                                 HMAC-SHA256 signature (X-Hub-Signature-256)
 *                                 against GITHUB_WEBHOOK_SECRET over the RAW
 *                                 request body, then publishes accepted
 *                                 events to the Service Bus topic
 *                                 `korenet-github-events`.
 *
 *   READ MCP tools (use a GitHub App installation token via Workload
 *   Identity; see GITHUB_APP_* env vars):
 *     github.getRepo                — repository metadata.
 *     github.listPullRequests       — list PRs by state / repo.
 *     github.listIssues             — list issues by state / repo.
 *     github.listWorkflowRuns       — recent Actions runs.
 *
 *   WRITE MCP tools (gated; only for the runbook / scribe agents):
 *     github.commentOnIssue         — post a comment on an issue or PR.
 *
 * Authentication:
 *   - Service Bus uses Workload Identity (DefaultAzureCredential).
 *   - GitHub App auth uses GITHUB_APP_ID + GITHUB_APP_PRIVATE_KEY (PEM, from
 *     Key Vault) + GITHUB_APP_INSTALLATION_ID. Per-tool we mint an
 *     installation access token via the Octokit `app` auth strategy.
 *
 * INVARIANT: This server never operates on a repository the GitHub App is
 * not installed on. The App installation grant defines the trust boundary.
 */
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
const mcp_js_1 = require("@modelcontextprotocol/sdk/server/mcp.js");
const stdio_js_1 = require("@modelcontextprotocol/sdk/server/stdio.js");
const streamableHttp_js_1 = require("@modelcontextprotocol/sdk/server/streamableHttp.js");
const identity_1 = require("@azure/identity");
const service_bus_1 = require("@azure/service-bus");
const rest_1 = require("@octokit/rest");
const auth_app_1 = require("@octokit/auth-app");
const express_1 = __importDefault(require("express"));
const zod_1 = require("zod");
const uuid_1 = require("uuid");
const webhook_js_1 = require("./webhook.js");
function log(correlationId, severity, message, data) {
    process.stdout.write(JSON.stringify({
        timestamp: new Date().toISOString(),
        source: 'mcp-github-server',
        correlationId,
        severity,
        message,
        ...(data !== undefined ? { data } : {}),
    }) + '\n');
}
// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------
const SB_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const GITHUB_WEBHOOK_SECRET = process.env['GITHUB_WEBHOOK_SECRET'];
const GITHUB_APP_ID = process.env['GITHUB_APP_ID'];
const GITHUB_APP_PRIVATE_KEY = process.env['GITHUB_APP_PRIVATE_KEY'];
const GITHUB_APP_INSTALLATION_ID = process.env['GITHUB_APP_INSTALLATION_ID'];
const GITHUB_EVENTS_TOPIC = 'korenet-github-events';
// Observability/desktop mode (e.g. Benjii Prime spawns this server locally with
// KORENET_MCP_MODE=observability). In this mode the inbound GitHub-webhook
// receiver is not used, so GITHUB_WEBHOOK_SECRET is not required, and the read
// tools may authenticate with a GITHUB_TOKEN (PAT) fallback when full GitHub App
// installation credentials are not provisioned on the desktop.
const OBSERVABILITY_MODE = process.env['KORENET_MCP_MODE'] === 'observability';
const GITHUB_TOKEN = process.env['GITHUB_TOKEN'] ?? process.env['GH_TOKEN'];
const HAS_APP_CREDS = Boolean(GITHUB_APP_ID && GITHUB_APP_PRIVATE_KEY && GITHUB_APP_INSTALLATION_ID);
if (!SB_NAMESPACE_FQDN) {
    log('startup', 'CRITICAL', 'SERVICE_BUS_NAMESPACE_FQDN env var is required');
    process.exit(1);
}
if (!OBSERVABILITY_MODE && (!GITHUB_WEBHOOK_SECRET || GITHUB_WEBHOOK_SECRET.length < 16)) {
    log('startup', 'CRITICAL', 'GITHUB_WEBHOOK_SECRET env var is required and must be \u226516 chars (shared secret with the GitHub App webhook config; sourced from Key Vault).');
    process.exit(1);
}
if (!HAS_APP_CREDS && !(OBSERVABILITY_MODE && GITHUB_TOKEN)) {
    log('startup', 'CRITICAL', 'GITHUB_APP_ID / GITHUB_APP_PRIVATE_KEY / GITHUB_APP_INSTALLATION_ID env vars are required (sourced from Key Vault; used to mint installation tokens for the read MCP tools). In observability mode a GITHUB_TOKEN (PAT) may be supplied instead.');
    process.exit(1);
}
// ---------------------------------------------------------------------------
// Azure + Octokit clients
// ---------------------------------------------------------------------------
const credential = new identity_1.DefaultAzureCredential();
const sbClient = new service_bus_1.ServiceBusClient(SB_NAMESPACE_FQDN, credential);
const githubEventsSender = sbClient.createSender(GITHUB_EVENTS_TOPIC);
const octokit = HAS_APP_CREDS
    ? new rest_1.Octokit({
        authStrategy: auth_app_1.createAppAuth,
        auth: {
            appId: GITHUB_APP_ID,
            privateKey: GITHUB_APP_PRIVATE_KEY,
            installationId: GITHUB_APP_INSTALLATION_ID,
        },
    })
    : new rest_1.Octokit({ auth: GITHUB_TOKEN });
// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------
// Repo path validation: `owner/repo`. The same character class GitHub itself
// enforces. Reject anything that would let a caller pivot the URL path.
const REPO_REGEX = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}\/[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
const RepoFullNameSchema = zod_1.z
    .string()
    .regex(REPO_REGEX, 'repo must be in `owner/repo` form (alnum/._-)');
function splitRepo(repo) {
    const i = repo.indexOf('/');
    return { owner: repo.slice(0, i), name: repo.slice(i + 1) };
}
// ---------------------------------------------------------------------------
// github.getRepo
// ---------------------------------------------------------------------------
const GetRepoInputSchema = zod_1.z.object({
    repo: RepoFullNameSchema,
    correlationId: zod_1.z.string().uuid().optional(),
});
// ---------------------------------------------------------------------------
// github.listPullRequests
// ---------------------------------------------------------------------------
const ListPullRequestsInputSchema = zod_1.z.object({
    repo: RepoFullNameSchema,
    state: zod_1.z.enum(['open', 'closed', 'all']).default('open'),
    perPage: zod_1.z.number().int().min(1).max(100).default(30),
    correlationId: zod_1.z.string().uuid().optional(),
});
// ---------------------------------------------------------------------------
// github.listIssues
// ---------------------------------------------------------------------------
const ListIssuesInputSchema = zod_1.z.object({
    repo: RepoFullNameSchema,
    state: zod_1.z.enum(['open', 'closed', 'all']).default('open'),
    perPage: zod_1.z.number().int().min(1).max(100).default(30),
    correlationId: zod_1.z.string().uuid().optional(),
});
// ---------------------------------------------------------------------------
// github.listWorkflowRuns
// ---------------------------------------------------------------------------
const ListWorkflowRunsInputSchema = zod_1.z.object({
    repo: RepoFullNameSchema,
    perPage: zod_1.z.number().int().min(1).max(100).default(20),
    status: zod_1.z
        .enum(['queued', 'in_progress', 'completed', 'success', 'failure', 'cancelled'])
        .optional(),
    correlationId: zod_1.z.string().uuid().optional(),
});
// ---------------------------------------------------------------------------
// github.commentOnIssue (WRITE; gated to scribe / runbook agents only)
// ---------------------------------------------------------------------------
const CommentOnIssueInputSchema = zod_1.z.object({
    repo: RepoFullNameSchema,
    issueNumber: zod_1.z.number().int().min(1),
    body: zod_1.z.string().min(1).max(65_536),
    correlationId: zod_1.z.string().uuid().optional(),
});
// ---------------------------------------------------------------------------
// Health + webhook endpoints
// ---------------------------------------------------------------------------
function createMcpServer() {
    const mcpServer = new mcp_js_1.McpServer({
        name: 'mcp-github-server',
        version: '1.0.0',
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('github_getRepo', 'Fetch metadata for a single repository the GitHub App is installed on. Returns owner, default branch, visibility, archived state, and the latest commit on the default branch.', GetRepoInputSchema.shape, async (input) => {
        const corrId = input.correlationId ?? (0, uuid_1.v4)();
        try {
            const { owner, name } = splitRepo(input.repo);
            const { data } = await octokit.repos.get({ owner, repo: name });
            return {
                content: [
                    {
                        type: 'text',
                        text: JSON.stringify({
                            success: true,
                            correlationId: corrId,
                            repo: {
                                fullName: data.full_name,
                                private: data.private,
                                defaultBranch: data.default_branch,
                                archived: data.archived,
                                disabled: data.disabled,
                                pushedAt: data.pushed_at,
                            },
                        }),
                    },
                ],
            };
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            log(corrId, 'HIGH', `github.getRepo failed: ${msg}`);
            throw new Error(`github.getRepo [correlationId=${corrId}]: ${msg}`);
        }
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('github_listPullRequests', 'List pull requests on a repository the GitHub App is installed on. Returns minimal PR metadata (number, title, state, head/base, author).', ListPullRequestsInputSchema.shape, async (input) => {
        const corrId = input.correlationId ?? (0, uuid_1.v4)();
        try {
            const { owner, name } = splitRepo(input.repo);
            const { data } = await octokit.pulls.list({
                owner,
                repo: name,
                state: input.state,
                per_page: input.perPage,
            });
            return {
                content: [
                    {
                        type: 'text',
                        text: JSON.stringify({
                            success: true,
                            correlationId: corrId,
                            count: data.length,
                            pulls: data.map((pr) => ({
                                number: pr.number,
                                title: pr.title,
                                state: pr.state,
                                draft: pr.draft,
                                user: pr.user?.login,
                                headRef: pr.head?.ref,
                                baseRef: pr.base?.ref,
                                createdAt: pr.created_at,
                                updatedAt: pr.updated_at,
                            })),
                        }),
                    },
                ],
            };
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            log(corrId, 'HIGH', `github.listPullRequests failed: ${msg}`);
            throw new Error(`github.listPullRequests [correlationId=${corrId}]: ${msg}`);
        }
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('github_listIssues', 'List issues on a repository the GitHub App is installed on. Pull requests are filtered out (Octokit returns both).', ListIssuesInputSchema.shape, async (input) => {
        const corrId = input.correlationId ?? (0, uuid_1.v4)();
        try {
            const { owner, name } = splitRepo(input.repo);
            const { data } = await octokit.issues.listForRepo({
                owner,
                repo: name,
                state: input.state,
                per_page: input.perPage,
            });
            // pull_request is set when Octokit emits a PR as an issue; filter
            // those out so this tool returns true issues only. `count` must
            // reflect the filtered length so consuming agents (SITREP, audit)
            // see a number that matches `issues.length` — otherwise they would
            // overcount any repo that has open PRs.
            const issues = data
                .filter((i) => !i.pull_request)
                .map((i) => ({
                number: i.number,
                title: i.title,
                state: i.state,
                user: i.user?.login,
                labels: Array.isArray(i.labels)
                    ? i.labels.map((l) => (typeof l === 'string' ? l : l.name)).filter(Boolean)
                    : [],
                createdAt: i.created_at,
                updatedAt: i.updated_at,
            }));
            return {
                content: [
                    {
                        type: 'text',
                        text: JSON.stringify({
                            success: true,
                            correlationId: corrId,
                            count: issues.length,
                            issues,
                        }),
                    },
                ],
            };
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            log(corrId, 'HIGH', `github.listIssues failed: ${msg}`);
            throw new Error(`github.listIssues [correlationId=${corrId}]: ${msg}`);
        }
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('github_listWorkflowRuns', 'List recent GitHub Actions workflow runs on a repository. Useful for the operational SITREP agents to correlate CI failures with bus events.', ListWorkflowRunsInputSchema.shape, async (input) => {
        const corrId = input.correlationId ?? (0, uuid_1.v4)();
        try {
            const { owner, name } = splitRepo(input.repo);
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            const opts = {
                owner,
                repo: name,
                per_page: input.perPage,
            };
            if (input.status) {
                opts['status'] = input.status;
            }
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            const { data } = await octokit.actions.listWorkflowRunsForRepo(opts);
            return {
                content: [
                    {
                        type: 'text',
                        text: JSON.stringify({
                            success: true,
                            correlationId: corrId,
                            count: data.total_count,
                            runs: data.workflow_runs.slice(0, input.perPage).map((r) => ({
                                id: r.id,
                                name: r.name,
                                status: r.status,
                                conclusion: r.conclusion,
                                headBranch: r.head_branch,
                                event: r.event,
                                createdAt: r.created_at,
                                htmlUrl: r.html_url,
                            })),
                        }),
                    },
                ],
            };
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            log(corrId, 'HIGH', `github.listWorkflowRuns failed: ${msg}`);
            throw new Error(`github.listWorkflowRuns [correlationId=${corrId}]: ${msg}`);
        }
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mcpServer.tool('github_commentOnIssue', 'Post a comment on an issue or PR (issues and PRs share the same comment endpoint). GATED \u2014 only the scribe / runbook agents should declare this tool; AGENTS.md lists the authorized set.', CommentOnIssueInputSchema.shape, async (input) => {
        const corrId = input.correlationId ?? (0, uuid_1.v4)();
        try {
            const { owner, name } = splitRepo(input.repo);
            const { data } = await octokit.issues.createComment({
                owner,
                repo: name,
                issue_number: input.issueNumber,
                body: input.body,
            });
            log(corrId, 'LOW', 'GitHub comment posted', {
                repo: input.repo,
                issueNumber: input.issueNumber,
                commentId: data.id,
            });
            return {
                content: [
                    {
                        type: 'text',
                        text: JSON.stringify({
                            success: true,
                            correlationId: corrId,
                            commentId: data.id,
                            htmlUrl: data.html_url,
                        }),
                    },
                ],
            };
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            log(corrId, 'CRITICAL', `github.commentOnIssue failed: ${msg}`);
            throw new Error(`github.commentOnIssue [correlationId=${corrId}]: ${msg}`);
        }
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
    let session;
    if (sessionId) {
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
            if (transport.sessionId) {
                sessions.delete(transport.sessionId);
            }
        };
        session = { server, transport };
        await server.connect(transport);
    }
    else {
        res.status(400).json({
            jsonrpc: '2.0',
            error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
            id: null,
        });
        return;
    }
    await session.transport.handleRequest(req, res, req.body);
}
function ensureStreamableMcpAcceptHeader(req) {
    const rawAccept = req.headers['accept'];
    const values = Array.isArray(rawAccept) ? rawAccept.flatMap((v) => v.split(',')) : typeof rawAccept === 'string' ? rawAccept.split(',') : [];
    const normalized = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
    if (normalized.some((v) => v.includes('application/json')) && normalized.some((v) => v.includes('text/event-stream')))
        return;
    const merged = Array.from(new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
    const accept = merged.join(', ');
    req.headers['accept'] = accept;
    const rh = req.rawHeaders;
    let patched = false;
    for (let i = 0; i < rh.length; i += 2) {
        if (rh[i]?.toLowerCase() === 'accept') {
            rh[i + 1] = accept;
            patched = true;
            break;
        }
    }
    if (!patched) {
        rh.push('accept', accept);
    }
}
const app = (0, express_1.default)();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
app.get(['/health', '/healthz'], (_req, res) => {
    res
        .status(200)
        .json({ status: 'ok', service: 'mcp-github-server', timestamp: new Date().toISOString() });
});
app.get('/readyz', (_req, res) => {
    if (!SB_NAMESPACE_FQDN || !GITHUB_WEBHOOK_SECRET) {
        return res.status(503).json({ status: 'not ready', reason: 'env vars not set' });
    }
    return res.status(200).json({ status: 'ready', service: 'mcp-github-server' });
});
// ---------------------------------------------------------------------------
// Inbound webhook endpoint: POST /api/github/webhook
// ---------------------------------------------------------------------------
//
// GitHub delivers POST requests here. We MUST verify the signature over the
// RAW request body (not the parsed JSON; re-serializing changes the bytes).
// We use express.raw + a length-bounded buffer; signature check runs FIRST,
// before any JSON parsing or business logic.
//
// We always respond 2xx after at-most-one publish attempt per event so
// GitHub doesn't retry-storm us on Service Bus issues; per-event publish
// failures are logged at CRITICAL for downstream alerting.
const RAW_BODY_LIMIT = '5mb'; // GitHub caps payloads at 25MB but most are well under 1MB.
const rawBodyParser = express_1.default.raw({ type: 'application/json', limit: RAW_BODY_LIMIT });
function captureRawBody(req, _res, next) {
    if (Buffer.isBuffer(req.body)) {
        req.rawBody = req.body;
    }
    next();
}
app.post('/api/github/webhook', rawBodyParser, captureRawBody, async (req, res) => {
    const headers = (0, webhook_js_1.extractGitHubHeaders)(req.headers);
    if (!headers) {
        // A request without the X-GitHub-* headers is a benign client error
        // (health probes, port scanners, misdirected traffic) — reject with 400
        // but log at LOW so it does not flood the HIGH-severity error stream.
        log('webhook-noheaders', 'LOW', 'GitHub webhook missing required headers (rejected)');
        res.status(400).json({ error: 'missing required X-GitHub-* headers' });
        return;
    }
    const corrId = headers.deliveryId;
    const rawBody = req.rawBody ?? Buffer.alloc(0);
    // 1) Signature verification \u2014 if this fails, do nothing else.
    if (!(0, webhook_js_1.verifyGitHubSignature)(headers.signature, rawBody, GITHUB_WEBHOOK_SECRET)) {
        log(corrId, 'CRITICAL', 'GitHub webhook signature verification failed', {
            event: headers.event,
            hookId: headers.hookId,
        });
        res.status(401).json({ error: 'invalid signature' });
        return;
    }
    // 2) Ping handshake.
    if (headers.event === 'ping') {
        log(corrId, 'LOW', 'GitHub webhook ping handshake received');
        res.status(200).json({ pong: true, deliveryId: headers.deliveryId });
        return;
    }
    // 3) Allow-list events. Anything else is silently dropped at 422 to avoid
    // a misconfigured hook smuggling arbitrary types onto the bus.
    if (!(0, webhook_js_1.isAllowedEvent)(headers.event)) {
        log(corrId, 'MEDIUM', `GitHub webhook event '${headers.event}' not on allow-list`, {
            hookId: headers.hookId,
        });
        res.status(422).json({ error: `event '${headers.event}' not allowed` });
        return;
    }
    // 4) Parse JSON now that the signature has been verified.
    let payload;
    try {
        payload = JSON.parse(rawBody.toString('utf8'));
    }
    catch {
        log(corrId, 'HIGH', 'GitHub webhook body was not valid JSON');
        res.status(400).json({ error: 'invalid JSON' });
        return;
    }
    // 5) Build envelope + publish to the bus.
    const envelope = (0, webhook_js_1.buildBusEnvelope)(headers.event, headers.deliveryId, payload);
    try {
        await githubEventsSender.sendMessages({
            body: envelope,
            contentType: 'application/json',
            correlationId: envelope.correlationId,
            subject: `github.${envelope.event}${envelope.action ? `.${envelope.action}` : ''}`,
            applicationProperties: {
                correlationId: envelope.correlationId,
                source: envelope.source,
                topic: envelope.topic,
                event: envelope.event,
                ...(envelope.action ? { action: envelope.action } : {}),
                ...(envelope.repository ? { repoFullName: envelope.repository.fullName } : {}),
            },
        });
        log(corrId, 'LOW', 'GitHub webhook event published to bus', {
            event: envelope.event,
            action: envelope.action,
            repo: envelope.repository?.fullName,
        });
        res.status(202).json({
            correlationId: corrId,
            event: envelope.event,
            action: envelope.action,
            published: true,
        });
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `Failed to publish GitHub event to ${GITHUB_EVENTS_TOPIC}: ${msg}`, {
            event: envelope.event,
        });
        // Return 202 anyway so GitHub doesn't retry-storm; the CRITICAL log
        // line is the alerting signal.
        res.status(202).json({
            correlationId: corrId,
            event: envelope.event,
            published: false,
            error: msg,
        });
    }
});
// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------
async function main() {
    const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';
    if (MCP_HTTP_ENABLED) {
        // The webhook route registers its own raw parser inline; the MCP /mcp
        // routes use express.json() which is safe to register globally here
        // because the webhook route is matched first by path.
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
        const transport = new stdio_js_1.StdioServerTransport();
        await server.connect(transport);
    }
    app.listen(PORT, () => {
        log('startup', 'LOW', `mcp-github-server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}; webhook at POST /api/github/webhook`);
    });
    const shutdown = async (signal) => {
        log('shutdown', 'LOW', `received ${signal}, closing Service Bus sender`);
        try {
            await githubEventsSender.close();
            await sbClient.close();
        }
        catch (err) {
            log('shutdown', 'MEDIUM', `error closing Service Bus client: ${err instanceof Error ? err.message : String(err)}`);
        }
        process.exit(0);
    };
    process.on('SIGINT', () => void shutdown('SIGINT'));
    process.on('SIGTERM', () => void shutdown('SIGTERM'));
}
main().catch((err) => {
    log('startup', 'CRITICAL', `mcp-github-server crashed: ${err instanceof Error ? err.message : String(err)}`);
    process.exit(1);
});
//# sourceMappingURL=index.js.map