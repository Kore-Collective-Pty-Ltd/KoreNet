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

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { DefaultAzureCredential, TokenCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { Octokit } from '@octokit/rest';
import { createAppAuth } from '@octokit/auth-app';
import express, { type Request, type Response, type NextFunction } from 'express';
import { z } from 'zod';
import { randomUUID } from 'node:crypto';

import {
  buildBusEnvelope,
  extractGitHubHeaders,
  isAllowedEvent,
  verifyGitHubSignature,
} from './webhook.js';
import {
  BoundedSessionRegistry,
  SampledCounter,
  createCachedReadinessProbe,
} from './stability.js';
import { createToolFailureResult } from './toolFailureResult.js';
import {
  GitReconciliationService,
  prRequestSchema,
  reconcileRequestSchema,
  repoRequestSchema,
} from './gitReconciliation.js';


type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
  close: () => Promise<void>;
};
// ---------------------------------------------------------------------------
// Structured logger
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: 'mcp-github-server',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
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
const INFRASTRUCTURE_ERRORS_TOPIC = 'korenet-infrastructure-errors';

function positiveInteger(name: string, fallback: number): number {
  const raw = process.env[name];
  if (raw === undefined) return fallback;
  const value = Number(raw);
  if (!Number.isInteger(value) || value < 1) {
    log('startup', 'CRITICAL', `${name} must be a positive integer`);
    process.exit(1);
  }
  return value;
}

const MCP_MAX_SESSIONS = positiveInteger('MCP_MAX_SESSIONS', 500);
const MCP_SESSION_TTL_MS = positiveInteger('MCP_SESSION_TTL_SECONDS', 900) * 1_000;
const WEBHOOK_REJECTION_LOG_INTERVAL_MS =
  positiveInteger('WEBHOOK_REJECTION_LOG_INTERVAL_SECONDS', 60) * 1_000;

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
  log(
    'startup',
    'CRITICAL',
    'GITHUB_WEBHOOK_SECRET env var is required and must be \u226516 chars (shared secret with the GitHub App webhook config; sourced from Key Vault).'
  );
  process.exit(1);
}
if (!HAS_APP_CREDS && !(OBSERVABILITY_MODE && GITHUB_TOKEN)) {
  log(
    'startup',
    'CRITICAL',
    'GITHUB_APP_ID / GITHUB_APP_PRIVATE_KEY / GITHUB_APP_INSTALLATION_ID env vars are required (sourced from Key Vault; used to mint installation tokens for the read MCP tools). In observability mode a GITHUB_TOKEN (PAT) may be supplied instead.'
  );
  process.exit(1);
}

// ---------------------------------------------------------------------------
// Azure + Octokit clients
// ---------------------------------------------------------------------------

const credential: TokenCredential = new DefaultAzureCredential();
const sbClient = new ServiceBusClient(SB_NAMESPACE_FQDN, credential);
const githubEventsSender = sbClient.createSender(GITHUB_EVENTS_TOPIC);
const infrastructureErrorsSender = sbClient.createSender(INFRASTRUCTURE_ERRORS_TOPIC);

async function publishInfrastructureError(
  correlationId: string,
  severity: Exclude<Severity, 'LOW'>,
  code: string,
  message: string,
  context: Record<string, unknown> = {}
): Promise<void> {
  const timestamp = new Date().toISOString();
  try {
    await infrastructureErrorsSender.sendMessages({
      body: {
        correlationId,
        severity,
        topic: INFRASTRUCTURE_ERRORS_TOPIC,
        source: 'mcp-github-server',
        timestamp,
        error: { code, message, category: 'infrastructure' },
        context,
      },
      contentType: 'application/json',
      correlationId,
      subject: `github-mcp.${code.toLowerCase()}`,
      applicationProperties: {
        correlationId,
        severity,
        source: 'mcp-github-server',
        code,
      },
    });
  } catch (error: unknown) {
    log(
      correlationId,
      'CRITICAL',
      `Failed to publish ${code} to ${INFRASTRUCTURE_ERRORS_TOPIC}: ${
        error instanceof Error ? error.message : String(error)
      }`
    );
  }
}

const octokit = HAS_APP_CREDS
  ? new Octokit({
      authStrategy: createAppAuth,
      auth: {
        appId: GITHUB_APP_ID,
        privateKey: GITHUB_APP_PRIVATE_KEY,
        installationId: GITHUB_APP_INSTALLATION_ID,
      },
    })
  : new Octokit({ auth: GITHUB_TOKEN });

const githubReadiness = createCachedReadinessProbe(
  async () => {
    if (HAS_APP_CREDS) {
      await octokit.apps.getInstallation({
        installation_id: Number(GITHUB_APP_INSTALLATION_ID),
      });
      return;
    }
    await octokit.users.getAuthenticated();
  },
  60_000,
  5_000
);
const rejectedWebhookLogCounter = new SampledCounter(WEBHOOK_REJECTION_LOG_INTERVAL_MS);
const readinessFailureCounter = new SampledCounter(60_000);
const capacityFailureCounter = new SampledCounter(60_000);

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------


// Repo path validation: `owner/repo`. The same character class GitHub itself
// enforces. Reject anything that would let a caller pivot the URL path.
const REPO_REGEX = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}\/[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
const RepoFullNameSchema = z
  .string()
  .regex(REPO_REGEX, 'repo must be in `owner/repo` form (alnum/._-)');

function splitRepo(repo: string): { owner: string; name: string } {
  const i = repo.indexOf('/');
  return { owner: repo.slice(0, i), name: repo.slice(i + 1) };
}

// ---------------------------------------------------------------------------
// github.getRepo
// ---------------------------------------------------------------------------

const GetRepoInputSchema = z.object({
  repo: RepoFullNameSchema,
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// github.listPullRequests
// ---------------------------------------------------------------------------

const ListPullRequestsInputSchema = z.object({
  repo: RepoFullNameSchema,
  state: z.enum(['open', 'closed', 'all']).default('open'),
  perPage: z.number().int().min(1).max(100).default(30),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// github.listIssues
// ---------------------------------------------------------------------------

const ListIssuesInputSchema = z.object({
  repo: RepoFullNameSchema,
  state: z.enum(['open', 'closed', 'all']).default('open'),
  perPage: z.number().int().min(1).max(100).default(30),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// github.listWorkflowRuns
// ---------------------------------------------------------------------------

const ListWorkflowRunsInputSchema = z.object({
  repo: RepoFullNameSchema,
  perPage: z.number().int().min(1).max(100).default(20),
  status: z
    .enum(['queued', 'in_progress', 'completed', 'success', 'failure', 'cancelled'])
    .optional(),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// github.commentOnIssue (WRITE; gated to scribe / runbook agents only)
// ---------------------------------------------------------------------------

const CommentOnIssueInputSchema = z.object({
  repo: RepoFullNameSchema,
  issueNumber: z.number().int().min(1),
  body: z.string().min(1).max(65_536),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// Health + webhook endpoints
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'mcp-github-server',
    version: '1.0.0',
  });
  const gitReconciliation = new GitReconciliationService(octokit, GITHUB_APP_INSTALLATION_ID);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'github_getRepo',
    'Fetch metadata for a single repository the GitHub App is installed on. Returns owner, default branch, visibility, archived state, and the latest commit on the default branch.',
    GetRepoInputSchema.shape,
    async (input: z.infer<typeof GetRepoInputSchema>) => {
      const corrId = input.correlationId ?? randomUUID();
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
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'HIGH', `github.getRepo failed: ${msg}`);
        return createToolFailureResult('github.getRepo', corrId, { repo: input.repo }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'github_listPullRequests',
    'List pull requests on a repository the GitHub App is installed on. Returns minimal PR metadata (number, title, state, head/base, author).',
    ListPullRequestsInputSchema.shape,
    async (input: z.infer<typeof ListPullRequestsInputSchema>) => {
      const corrId = input.correlationId ?? randomUUID();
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
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'HIGH', `github.listPullRequests failed: ${msg}`);
        return createToolFailureResult('github.listPullRequests', corrId, { repo: input.repo, state: input.state }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'github_listIssues',
    'List issues on a repository the GitHub App is installed on. Pull requests are filtered out (Octokit returns both).',
    ListIssuesInputSchema.shape,
    async (input: z.infer<typeof ListIssuesInputSchema>) => {
      const corrId = input.correlationId ?? randomUUID();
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
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'HIGH', `github.listIssues failed: ${msg}`);
        return createToolFailureResult('github.listIssues', corrId, { repo: input.repo, state: input.state }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'github_listWorkflowRuns',
    'List recent GitHub Actions workflow runs on a repository. Useful for the operational SITREP agents to correlate CI failures with bus events.',
    ListWorkflowRunsInputSchema.shape,
    async (input: z.infer<typeof ListWorkflowRunsInputSchema>) => {
      const corrId = input.correlationId ?? randomUUID();
      try {
        const { owner, name } = splitRepo(input.repo);
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const opts: Record<string, unknown> = {
          owner,
          repo: name,
          per_page: input.perPage,
        };
        if (input.status) {
          opts['status'] = input.status;
        }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const { data } = await octokit.actions.listWorkflowRunsForRepo(opts as any);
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
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'HIGH', `github.listWorkflowRuns failed: ${msg}`);
        return createToolFailureResult('github.listWorkflowRuns', corrId, { repo: input.repo, status: input.status }, err);
      }
    }
  );

  const registerGitReadTool = (
    name: string,
    description: string,
    schema: Record<string, z.ZodTypeAny>,
    operation: (input: Record<string, unknown>) => Promise<Record<string, unknown>>,
  ): void => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer.tool as any)(name, description, schema, async (rawInput: Record<string, unknown>) => {
      const correlationId = typeof rawInput['correlationId'] === 'string' ? rawInput['correlationId'] : randomUUID();
      try {
        const input = { ...rawInput, correlationId };
        const payload = await operation(input);
        log(correlationId, 'LOW', name, { readOnly: true });
        return { content: [{ type: 'text', text: JSON.stringify({ success: true, correlationId, ...payload }) }] };
      } catch (error: unknown) {
        log(correlationId, 'HIGH', `${name} failed`, {
          error: error instanceof Error ? error.message : 'Unknown Git reconciliation error',
        });
        await publishInfrastructureError(
          correlationId,
          'HIGH',
          'GIT_RECONCILIATION_READ_FAILED',
          error instanceof Error ? error.message : 'Git reconciliation read failed',
          { operation: name },
        );
        return createToolFailureResult(name, correlationId, { readOnly: true }, error);
      }
    });
  };

  const requiredCorrelationId = z.string().uuid();
  const reconcileShape = {
    repo: z.string().regex(REPO_REGEX),
    sourceBranch: z.string().min(1).max(240),
    targetBranch: z.string().min(1).max(240),
    sourceSha: z.string().regex(/^[0-9a-f]{40}$/i),
    targetSha: z.string().regex(/^[0-9a-f]{40}$/i),
    correlationId: requiredCorrelationId,
  };
  const repositoryShape = { repo: RepoFullNameSchema, correlationId: requiredCorrelationId };
  const pullRequestShape = {
    repo: RepoFullNameSchema,
    pullNumber: z.number().int().min(1),
    correlationId: requiredCorrelationId,
  };

  registerGitReadTool(
    'git.reconcile.plan',
    'Analyze an exact source/target SHA pair for ancestor, divergence, changed paths and unresolved merge conflicts. Read-only; no branch refs are changed.',
    reconcileShape,
    async (raw) => {
      const input = reconcileRequestSchema.parse(raw);
      return { ...(await gitReconciliation.reconcilePlan(input)), planOnly: true };
    },
  );
  registerGitReadTool(
    'git.reconcile.preview',
    'Preview a three-way merge in an isolated ephemeral worktree pinned to exact source and target SHAs. No commit, push or branch mutation is performed.',
    reconcileShape,
    async (raw) => {
      const input = reconcileRequestSchema.parse(raw);
      const plan = await gitReconciliation.reconcilePlan(input);
      return {
        repository: plan.repository,
        sourceSha: plan.sourceSha,
        targetSha: plan.targetSha,
        commonAncestorSha: plan.commonAncestorSha,
        changedPaths: [...new Set([...plan.sourceChangedPaths, ...plan.targetChangedPaths])],
        conflicts: plan.conflicts,
        mergeable: plan.mergeable,
        previewOnly: true,
      };
    },
  );
  registerGitReadTool(
    'git.reconcile.conflicts',
    'Return the exact unresolved path inventory and classification for an exact pinned three-way merge. No automatic conflict resolution is attempted.',
    reconcileShape,
    async (raw) => {
      const input = reconcileRequestSchema.parse(raw);
      const plan = await gitReconciliation.reconcilePlan(input);
      return {
        repository: plan.repository,
        sourceSha: plan.sourceSha,
        targetSha: plan.targetSha,
        commonAncestorSha: plan.commonAncestorSha,
        conflicts: plan.conflicts,
        unresolvedCount: plan.conflicts.length,
        requiresSecurityOwnerReview: plan.conflicts.some((conflict) => conflict.classification === 'SECURITY_OWNER_REVIEW'),
      };
    },
  );
  registerGitReadTool(
    'git.reconcile.dependencies',
    'Build a dependency graph from explicit Depends-On / Blocked-By pull-request body lines and return a topological sequence plus cycles.',
    repositoryShape,
    async (raw) => gitReconciliation.pullRequestDependencies(repoRequestSchema.parse(raw)),
  );
  registerGitReadTool(
    'git.reconcile.validate',
    'Validate the exact requested source/target branch heads, merge base and conflict-free three-way merge preview. A clean preview is not CI or merge approval.',
    reconcileShape,
    async (raw) => {
      const plan = await gitReconciliation.reconcilePlan(reconcileRequestSchema.parse(raw));
      return {
        repository: plan.repository,
        sourceSha: plan.sourceSha,
        targetSha: plan.targetSha,
        commonAncestorSha: plan.commonAncestorSha,
        valid: plan.mergeable && plan.conflicts.length === 0,
        status: plan.mergeable ? 'VALID_PREVIEW_ONLY' : 'BLOCKED_UNRESOLVED_CONFLICTS',
        conflicts: plan.conflicts,
        ciValidated: false,
        executionPerformed: false,
      };
    },
  );
  registerGitReadTool(
    'git.reconcile.status',
    'Read the configured repository default branch and open pull-request divergence using GitHub compare results. Read-only snapshot.',
    repositoryShape,
    async (raw) => gitReconciliation.repositoryStatus(repoRequestSchema.parse(raw)),
  );
  registerGitReadTool(
    'git.estate.inspect',
    'Inspect only repositories explicitly configured in GIT_RECONCILE_ALLOWED_REPOSITORIES and visible to this GitHub App installation.',
    { correlationId: requiredCorrelationId },
    async () => gitReconciliation.inspectEstate(),
  );
  registerGitReadTool(
    'git.pr.readiness',
    'Evaluate exact-current-head checks, branch protection, review approvals and GitHub mergeability for a pull request. Any missing evidence is NOT READY.',
    pullRequestShape,
    async (raw) => gitReconciliation.pullRequestReadiness(prRequestSchema.parse(raw)),
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'github_commentOnIssue',
    'Post a comment on an issue or PR (issues and PRs share the same comment endpoint). GATED \u2014 only the scribe / runbook agents should declare this tool; AGENTS.md lists the authorized set.',
    CommentOnIssueInputSchema.shape,
    async (input: z.infer<typeof CommentOnIssueInputSchema>) => {
      const corrId = input.correlationId ?? randomUUID();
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
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `github.commentOnIssue failed: ${msg}`);
        return createToolFailureResult('github.commentOnIssue', corrId, { repo: input.repo, issueNumber: input.issueNumber }, err);
      }
    }
  );

  return mcpServer;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) {
    return body.some(isInitializeRequestBody);
  }
  if (body === null || typeof body !== 'object') {
    return false;
  }
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(
  sessions: BoundedSessionRegistry<StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  await sessions.pruneExpired();
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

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
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    let createdSession: StatefulMcpSession | undefined = undefined;
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => randomUUID(),
      onsessioninitialized: (newSessionId) => {
        sessions.add(newSessionId, createdSession!);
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

    createdSession = {
      server,
      transport,
      close: async () => {
        await transport.close();
        await server.close();
      },
    };
    session = createdSession;
    await server.connect(transport);
  } else {
    res.status(400).json({
      jsonrpc: '2.0',
      error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
      id: null,
    });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

function ensureStreamableMcpAcceptHeader(req: Request): void {
  const rawAccept = req.headers['accept'];
  const values = Array.isArray(rawAccept) ? rawAccept.flatMap((v) => v.split(',')) : typeof rawAccept === 'string' ? rawAccept.split(',') : [];
  const normalized = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
  if (normalized.some((v) => v.includes('application/json')) && normalized.some((v) => v.includes('text/event-stream'))) return;
  const merged = Array.from(new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
  const accept = merged.join(', ');
  req.headers['accept'] = accept;
  const rh = req.rawHeaders;
  let patched = false;
  for (let i = 0; i < rh.length; i += 2) { if (rh[i]?.toLowerCase() === 'accept') { rh[i + 1] = accept; patched = true; break; } }
  if (!patched) { rh.push('accept', accept); }
}

const app = express();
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
  return void githubReadiness().then(async (result) => {
    if (!result.ready) {
      const sample = readinessFailureCounter.record();
      if (sample.emit) {
        const correlationId = randomUUID();
        log(correlationId, 'HIGH', 'GitHub App authentication readiness check failed', {
          reason: result.reason,
          checkedAt: result.checkedAt,
          suppressedSinceLastEvent: sample.suppressed,
        });
        await publishInfrastructureError(
          correlationId,
          'HIGH',
          'GITHUB_APP_AUTH_UNAVAILABLE',
          result.reason ?? 'GitHub App authentication readiness check failed',
          {
            checkedAt: result.checkedAt,
            suppressedSinceLastEvent: sample.suppressed,
          }
        );
      }
      res.status(503).json({
        status: 'not ready',
        service: 'mcp-github-server',
        reason: 'GitHub App authentication unavailable',
        checkedAt: result.checkedAt,
      });
      return;
    }
    res.status(200).json({
      status: 'ready',
      service: 'mcp-github-server',
      githubAppAuthenticated: true,
      checkedAt: result.checkedAt,
    });
  });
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

// Capture the raw bytes on a custom property so the handler can hash them.
interface RawBodyRequest extends Request {
  rawBody?: Buffer;
}

const rawBodyParser = express.raw({ type: 'application/json', limit: RAW_BODY_LIMIT });

function captureRawBody(req: RawBodyRequest, _res: Response, next: NextFunction): void {
  if (Buffer.isBuffer(req.body)) {
    req.rawBody = req.body;
  }
  next();
}

app.post(
  '/api/github/webhook',
  rawBodyParser,
  captureRawBody,
  async (req: RawBodyRequest, res: Response) => {
    const headers = extractGitHubHeaders(req.headers as Record<string, unknown>);
    if (!headers) {
      // A request without the X-GitHub-* headers is a benign client error
      // (health probes, port scanners, misdirected traffic) — reject with 400
      // but log at LOW so it does not flood the HIGH-severity error stream.
      const sample = rejectedWebhookLogCounter.record();
      if (sample.emit) {
        log('webhook-noheaders', 'LOW', 'GitHub webhook missing required headers (rejected)', {
          suppressedSinceLastLog: sample.suppressed,
        });
      }
      res.status(400).json({ error: 'missing required X-GitHub-* headers' });
      return;
    }
    const corrId = headers.deliveryId;
    const rawBody = req.rawBody ?? Buffer.alloc(0);

    // 1) Signature verification \u2014 if this fails, do nothing else.
    if (!verifyGitHubSignature(headers.signature, rawBody, GITHUB_WEBHOOK_SECRET!)) {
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
    if (!isAllowedEvent(headers.event)) {
      log(corrId, 'MEDIUM', `GitHub webhook event '${headers.event}' not on allow-list`, {
        hookId: headers.hookId,
      });
      res.status(422).json({ error: `event '${headers.event}' not allowed` });
      return;
    }

    // 4) Parse JSON now that the signature has been verified.
    let payload: Record<string, unknown>;
    try {
      payload = JSON.parse(rawBody.toString('utf8')) as Record<string, unknown>;
    } catch {
      log(corrId, 'HIGH', 'GitHub webhook body was not valid JSON');
      res.status(400).json({ error: 'invalid JSON' });
      return;
    }

    // 5) Build envelope + publish to the bus.
    const envelope = buildBusEnvelope(headers.event, headers.deliveryId, payload);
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
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      log(corrId, 'CRITICAL', `Failed to publish GitHub event to ${GITHUB_EVENTS_TOPIC}: ${msg}`, {
        event: envelope.event,
      });
      await publishInfrastructureError(
        corrId,
        'CRITICAL',
        'GITHUB_EVENT_PUBLISH_FAILED',
        msg,
        { event: envelope.event }
      );
      // Return 202 anyway so GitHub doesn't retry-storm; the CRITICAL log
      // line is the alerting signal.
      res.status(202).json({
        correlationId: corrId,
        event: envelope.event,
        published: false,
        error: msg,
      });
    }
  }
);

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';
  let sessions: BoundedSessionRegistry<StatefulMcpSession> | undefined;

  if (MCP_HTTP_ENABLED) {
    // The webhook route registers its own raw parser inline; the MCP /mcp
    // routes use express.json() which is safe to register globally here
    // because the webhook route is matched first by path.
    app.use(express.json());
    sessions = new BoundedSessionRegistry<StatefulMcpSession>(
      MCP_MAX_SESSIONS,
      MCP_SESSION_TTL_MS
    );
    app.all('/mcp', async (req, res, next) => {
      try {
        ensureStreamableMcpAcceptHeader(req);
        await handleMcpHttpRequest(sessions!, req, res);
      } catch (err: unknown) {
        if (err instanceof Error && err.message === 'MCP_SESSION_CAPACITY_EXCEEDED') {
          const sample = capacityFailureCounter.record();
          if (sample.emit) {
            const correlationId = randomUUID();
            log(correlationId, 'HIGH', 'MCP session capacity exceeded', {
              maxSessions: MCP_MAX_SESSIONS,
              suppressedSinceLastEvent: sample.suppressed,
            });
            await publishInfrastructureError(
              correlationId,
              'HIGH',
              'MCP_SESSION_CAPACITY_EXCEEDED',
              'MCP session capacity exceeded',
              {
                maxSessions: MCP_MAX_SESSIONS,
                suppressedSinceLastEvent: sample.suppressed,
              }
            );
          }
          res.status(503).json({
            jsonrpc: '2.0',
            error: { code: -32002, message: 'Server session capacity exceeded; retry later' },
            id: null,
          });
          return;
        }
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    const transport = new StdioServerTransport();
    await server.connect(transport);
  }

  app.listen(PORT, () => {
    log(
      'startup',
      'LOW',
      `mcp-github-server listening on :${PORT}${
        MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''
      }; webhook at POST /api/github/webhook`
    );
  });

  const shutdown = async (signal: string): Promise<void> => {
    log('shutdown', 'LOW', `received ${signal}, closing Service Bus sender`);
    try {
      await sessions?.closeAll();
      await githubEventsSender.close();
      await infrastructureErrorsSender.close();
      await sbClient.close();
    } catch (err: unknown) {
      log(
        'shutdown',
        'MEDIUM',
        `error closing Service Bus client: ${err instanceof Error ? err.message : String(err)}`
      );
    }
    process.exit(0);
  };
  process.on('SIGINT', () => void shutdown('SIGINT'));
  process.on('SIGTERM', () => void shutdown('SIGTERM'));
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `mcp-github-server crashed: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
