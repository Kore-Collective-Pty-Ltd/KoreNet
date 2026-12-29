/**
 * KoreNet MCP Go-Live Server
 *
 * Enterprise go-live / deployment / rollout orchestration tools for the agent
 * fleet. Exposes:
 *   - golive.getGoLiveReadiness      (READ)  PNR-armed + kill-switch + verdict
 *   - golive.getDeploymentStatus     (READ)  image / rollout health per service
 *   - golive.getRolloutHealth        (READ)  ready/updated/available replica gate
 *   - golive.proposeRolloutRunbook   (PROPOSE, gated) health-gated rollout with
 *                                            auto-rollback — returns a LICK-signed
 *                                            runbook PROPOSAL; never executes.
 *
 * Doctrine:
 *   • READ tools never modify deployment, rollout, ledger or settlement state.
 *   • The only state-changing capability is *proposing* a runbook. Execution is
 *     performed exclusively by the runbook-executor after a human supplies the
 *     exact confirmation phrase `CONFIRM RUNBOOK EXECUTION: <runbookId>`.
 *   • LICK-HMAC signed outbound requests; PNR preflight gated (refuses to serve
 *     when state != Armed or kill-switch is armed); Workload Identity Bearer.
 *   • Fails closed on any sovereign-dependency unreachability. No stubs, no
 *     simulated data, no silent fallbacks.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';
import { createHmac } from 'crypto';
import { createToolFailureResult } from './toolFailureResult.js';
import { deploymentStatusSource } from './deploymentStatusSource.js';
import { listKubernetesDeployments } from './kubernetesDeploymentStatus.js';

type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};

// ---------------------------------------------------------------------------
// Structured logger
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: 'mcp-golive-server',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

// ---------------------------------------------------------------------------
// Configuration (fail-closed: required env vars must be present)
// ---------------------------------------------------------------------------

const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const configuredKoreNetApiScope =
  process.env['KORENET_API_SCOPE'] ??
  (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');
const KORENET_API_SCOPE =
  configuredKoreNetApiScope === 'api://korenet-api/.default'
    ? 'api://korenet-production/.default'
    : configuredKoreNetApiScope;
const KORE_LICK_HMAC_KEY = process.env['KORE_LICK_HMAC_KEY'];
const PNR_PREFLIGHT_URL = process.env['PNR_PREFLIGHT_URL'];
const PNR_PREFLIGHT_DISABLED = process.env['PNR_PREFLIGHT_DISABLED'] === 'true';
const PNR_PREFLIGHT_TOKEN = process.env['PNR_PREFLIGHT_TOKEN'];

// Read-tool API paths (configurable so operators can retarget without rebuild).
const DEPLOYMENT_STATUS_PATH =
  process.env['GOLIVE_DEPLOYMENT_STATUS_PATH'] ?? '/api/v1/fleet/deployments';
const ROLLOUT_HEALTH_PATH =
  process.env['GOLIVE_ROLLOUT_HEALTH_PATH'] ?? '/api/v1/fleet/deployments';
const DEPLOYMENT_STATUS_SOURCE = deploymentStatusSource(
  process.env['GOLIVE_DEPLOYMENT_STATUS_SOURCE']
);

for (const [name, value] of [
  ['KORENET_API_BASE_URL', KORENET_API_BASE_URL],
  ['KORE_LICK_HMAC_KEY', KORE_LICK_HMAC_KEY],
]) {
  if (!value) {
    log('startup', 'CRITICAL', `${name} env var is required (fail-closed)`);
    process.exit(1);
  }
}

if (configuredKoreNetApiScope !== KORENET_API_SCOPE) {
  log('startup', 'MEDIUM', 'Normalized retired KoreNet API Entra scope', {
    configuredScope: configuredKoreNetApiScope,
    effectiveScope: KORENET_API_SCOPE,
  });
}

if (!PNR_PREFLIGHT_URL && !PNR_PREFLIGHT_DISABLED) {
  log(
    'startup',
    'CRITICAL',
    'PNR_PREFLIGHT_URL is unset and PNR_PREFLIGHT_DISABLED is not "true" (fail-closed)'
  );
  process.exit(1);
}

// ---------------------------------------------------------------------------
// LICK HMAC signer (matches Common.Fabric.Security.LickSigner contract)
// ---------------------------------------------------------------------------

interface LickEnvelope {
  signature: string;
  timestamp: string;
  nonce: string;
}

function lickSign(payload: string): LickEnvelope {
  const timestamp = new Date().toISOString();
  const nonce = uuidv4();
  const canonical = `${timestamp}\n${nonce}\n${payload}`;
  const signature = createHmac('sha256', KORE_LICK_HMAC_KEY!).update(canonical).digest('hex');
  return { signature, timestamp, nonce };
}

// ---------------------------------------------------------------------------
// PNR preflight (fail-closed if kill-switch armed or PNR unreachable)
// ---------------------------------------------------------------------------

interface PnrStatus {
  state?: 'Armed' | 'Disarmed' | string | number;
  State?: 'Armed' | 'Disarmed' | string | number;
  killSwitchArmed?: boolean;
  KillSwitchArmed?: boolean;
}

function pnrStateIsArmed(state: PnrStatus['state']): boolean {
  if (typeof state === 'number') return state === 1;
  if (typeof state === 'string') return state.toLowerCase() === 'armed' || state === '1';
  return false;
}

function pickStateField(body: PnrStatus): PnrStatus['state'] | undefined {
  return body.state ?? body.State;
}

function pickKillSwitchArmedField(body: PnrStatus): boolean | undefined {
  if (typeof body.killSwitchArmed === 'boolean') return body.killSwitchArmed;
  if (typeof body.KillSwitchArmed === 'boolean') return body.KillSwitchArmed;
  return undefined;
}

interface PnrEvaluation {
  armed: boolean;
  killSwitchArmed: boolean;
  rawState: string;
}

/**
 * Fetch + validate the PNR go-live status. Returns the parsed evaluation for
 * callers that want to *report* readiness. Throws (fail-closed) only on
 * unreachable / malformed PNR — a well-formed "not armed" is returned, not
 * thrown, so golive.getGoLiveReadiness can surface a NOT-READY verdict.
 */
async function pnrEvaluate(correlationId: string): Promise<PnrEvaluation> {
  const headers: Record<string, string> = {
    'x-correlation-id': correlationId,
    Accept: 'application/json',
  };
  if (PNR_PREFLIGHT_TOKEN) {
    headers['Authorization'] = `Bearer ${PNR_PREFLIGHT_TOKEN}`;
  }
  const r = await fetch(`${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`, {
    method: 'GET',
    headers,
  });
  if (!r.ok) {
    throw new Error(`PNR preflight HTTP ${r.status}`);
  }
  const raw: unknown = await r.json();
  if (raw === null || typeof raw !== 'object') {
    throw new Error('PNR_PREFLIGHT_MALFORMED_RESPONSE: status response was not a JSON object');
  }
  const body = raw as PnrStatus;
  const stateField = pickStateField(body);
  const killSwitchField = pickKillSwitchArmedField(body);
  if (
    stateField === undefined ||
    (typeof stateField !== 'string' && typeof stateField !== 'number')
  ) {
    throw new Error(
      `PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid state (state=${String(stateField)})`
    );
  }
  if (typeof killSwitchField !== 'boolean') {
    throw new Error(
      `PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid killSwitchArmed (killSwitchArmed=${String(
        killSwitchField
      )})`
    );
  }
  return {
    armed: pnrStateIsArmed(stateField),
    killSwitchArmed: killSwitchField,
    rawState: String(stateField),
  };
}

/**
 * Gate a request the same way the runbook-executor does: refuse to serve when
 * PNR is not armed or the kill-switch is armed. Used by every tool that reaches
 * the KoreNet API so a disarmed / killed platform cannot be probed for a rollout.
 */
async function pnrPreflight(correlationId: string): Promise<void> {
  if (PNR_PREFLIGHT_DISABLED) {
    return;
  }
  try {
    const evalr = await pnrEvaluate(correlationId);
    if (evalr.killSwitchArmed) {
      throw new Error('PNR kill-switch armed — refusing to serve');
    }
    if (!evalr.armed) {
      throw new Error(`PNR not Armed (state=${evalr.rawState})`);
    }
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    log(correlationId, 'CRITICAL', `PNR preflight failed (fail-closed): ${msg}`);
    throw new Error(`PNR preflight failed: ${msg}`);
  }
}

// ---------------------------------------------------------------------------
// Authenticated KoreNet API client (Workload Identity + LICK-HMAC)
// ---------------------------------------------------------------------------

const credential = new DefaultAzureCredential();

async function koreGet<T>(path: string, correlationId: string): Promise<T> {
  await pnrPreflight(correlationId);

  let bearer: string;
  try {
    const tokenResponse = await credential.getToken(KORENET_API_SCOPE);
    if (!tokenResponse?.token) {
      throw new Error(`Workload Identity returned empty token for scope ${KORENET_API_SCOPE}`);
    }
    bearer = tokenResponse.token;
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    log(correlationId, 'CRITICAL', `Token acquisition failed (fail-closed): ${msg}`);
    throw new Error(`Token acquisition failed (fail-closed): ${msg}`);
  }

  const lick = lickSign(`${correlationId}\n${path}`);
  const url = `${KORENET_API_BASE_URL}${path}`;

  const response = await fetch(url, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${bearer}`,
      'x-correlation-id': correlationId,
      'X-Kore-LICK-Signature': lick.signature,
      'X-Kore-LICK-Timestamp': lick.timestamp,
      'X-Kore-LICK-Nonce': lick.nonce,
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`KoreNet API ${response.status} for ${path}: ${body.slice(0, 256)}`);
  }

  // Tolerant parse: upstream may return plain-text (e.g. "Healthy"); avoid a JSON parse throw.
  const text = await response.text();
  if (text.length === 0) return {} as unknown as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    return { status: text.trim(), raw: text } as unknown as T;
  }
}

// ---------------------------------------------------------------------------
// Rollout health gate evaluation
// ---------------------------------------------------------------------------

interface DeploymentRecord {
  service?: string;
  name?: string;
  namespace?: string;
  image?: string;
  desiredReplicas?: number;
  readyReplicas?: number;
  updatedReplicas?: number;
  availableReplicas?: number;
}

interface HealthGate {
  healthy: boolean;
  reasons: string[];
}

/**
 * A deployment is "healthy" (safe to promote past / roll onward) only when the
 * new ReplicaSet is fully updated, ready and available. Fail-closed: any missing
 * field is treated as not-healthy rather than assumed satisfied.
 */
function evaluateHealthGate(d: DeploymentRecord): HealthGate {
  const reasons: string[] = [];
  const desired = d.desiredReplicas;
  if (typeof desired !== 'number' || desired <= 0) {
    return { healthy: false, reasons: ['desiredReplicas missing or <= 0 (fail-closed)'] };
  }
  if ((d.readyReplicas ?? 0) < desired) {
    reasons.push(`ready ${d.readyReplicas ?? 0}/${desired}`);
  }
  if ((d.updatedReplicas ?? 0) < desired) {
    reasons.push(`updated ${d.updatedReplicas ?? 0}/${desired}`);
  }
  if ((d.availableReplicas ?? 0) < desired) {
    reasons.push(`available ${d.availableReplicas ?? 0}/${desired}`);
  }
  return { healthy: reasons.length === 0, reasons };
}

interface DeploymentStatusReadResult {
  deployments: DeploymentRecord[];
  statusSource: 'api' | 'k8s';
  attempts?: Array<{ source: 'api' | 'k8s'; outcome: 'ok' | 'error'; error?: string }>;
}

async function readApiDeploymentRecords(
  path: string,
  correlationId: string
): Promise<DeploymentRecord[]> {
  const raw = await koreGet<{ deployments?: DeploymentRecord[] } | DeploymentRecord[]>(
    path,
    correlationId
  );
  return Array.isArray(raw) ? raw : raw.deployments ?? [];
}

async function readKubernetesDeploymentRecords(service?: string, correlationId = 'startup'): Promise<DeploymentRecord[]> {
  const deployments = await listKubernetesDeployments(correlationId);
  if (!service) return deployments;
  return deployments.filter((d) => d.service === service || d.name === service);
}

/**
 * Read deployment truth from the configured authoritative source. Kubernetes is
 * the default because /api/v1/fleet/deployments is not a guaranteed KoreNet API
 * contract. AUTO is explicit operator configuration, not a silent fallback: the
 * selected source and every attempt are returned to callers.
 */
async function readDeploymentRecords(
  path: string,
  service: string | undefined,
  correlationId: string
): Promise<DeploymentStatusReadResult> {
  await pnrPreflight(correlationId);

  if (DEPLOYMENT_STATUS_SOURCE === 'k8s') {
    return {
      deployments: await readKubernetesDeploymentRecords(service, correlationId),
      statusSource: 'k8s',
    };
  }

  if (DEPLOYMENT_STATUS_SOURCE === 'api') {
    return {
      deployments: await readApiDeploymentRecords(path, correlationId),
      statusSource: 'api',
    };
  }

  const attempts: NonNullable<DeploymentStatusReadResult['attempts']> = [];
  try {
    const deployments = await readKubernetesDeploymentRecords(service, correlationId);
    attempts.push({ source: 'k8s', outcome: 'ok' });
    return { deployments, statusSource: 'k8s', attempts };
  } catch (err) {
    attempts.push({
      source: 'k8s',
      outcome: 'error',
      error: err instanceof Error ? err.message : String(err),
    });
  }

  try {
    const deployments = await readApiDeploymentRecords(path, correlationId);
    attempts.push({ source: 'api', outcome: 'ok' });
    return { deployments, statusSource: 'api', attempts };
  } catch (err) {
    attempts.push({
      source: 'api',
      outcome: 'error',
      error: err instanceof Error ? err.message : String(err),
    });
  }

  throw new Error(`AUTO deployment status source failed closed: ${JSON.stringify(attempts)}`);
}

// ---------------------------------------------------------------------------
// MCP server + tools
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'mcp-golive-server',
    version: '7.7.8',
  });

  // Dual-register: expose every tool under a dot-free (compliant) name AND its
  // legacy dotted name so existing callers keep working during migration.
  {
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) {
        try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ }
      }
      return registration;
    };
  }

  // --- golive.getGoLiveReadiness (READ) ---
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'golive.getGoLiveReadiness',
    'Evaluate go-live readiness: PNR armed state + kill-switch. Returns a READY / NOT-READY verdict with reasons. READ-ONLY; does not arm, launch, or change state.',
    {},
    async () => {
      const correlationId = uuidv4();
      try {
        if (PNR_PREFLIGHT_DISABLED) {
          return {
            content: [
              {
                type: 'text',
                text: JSON.stringify({
                  ready: false,
                  verdict: 'UNKNOWN',
                  reason: 'PNR preflight disabled — readiness cannot be asserted',
                  correlationId,
                }),
              },
            ],
          };
        }
        const evalr = await pnrEvaluate(correlationId);
        const ready = evalr.armed && !evalr.killSwitchArmed;
        const reasons: string[] = [];
        if (!evalr.armed) reasons.push(`PNR not armed (state=${evalr.rawState})`);
        if (evalr.killSwitchArmed) reasons.push('kill-switch armed');
        log(correlationId, 'LOW', 'golive.getGoLiveReadiness', { ready });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                ready,
                verdict: ready ? 'READY' : 'NOT-READY',
                armed: evalr.armed,
                killSwitchArmed: evalr.killSwitchArmed,
                pnrState: evalr.rawState,
                reasons,
                correlationId,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `golive.getGoLiveReadiness failed: ${msg}`);
        return createToolFailureResult('golive.getGoLiveReadiness', correlationId, {}, err);
      }
    }
  );

  // --- golive.getDeploymentStatus (READ) ---
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'golive.getDeploymentStatus',
    'Read current deployment image + replica status per service via the KoreNet API. Optional service filter. READ-ONLY.',
    {
      service: z
        .string()
        .optional()
        .describe('Optional service name to filter (e.g. "korenet-infrastructure-fastapi")'),
    },
    async ({ service }: { service?: string }) => {
      const correlationId = uuidv4();
      try {
        const path = service
          ? `${DEPLOYMENT_STATUS_PATH}?service=${encodeURIComponent(service)}`
          : DEPLOYMENT_STATUS_PATH;
        const result = await readDeploymentRecords(path, service, correlationId);
        const enriched = result.deployments.map((d) => ({ ...d, healthGate: evaluateHealthGate(d) }));
        log(correlationId, 'LOW', 'golive.getDeploymentStatus', {
          service: service ?? '*',
          count: enriched.length,
          statusSource: result.statusSource,
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                deployments: enriched,
                statusSource: result.statusSource,
                configuredSource: DEPLOYMENT_STATUS_SOURCE,
                ...(result.attempts ? { attempts: result.attempts } : {}),
                correlationId,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `golive.getDeploymentStatus failed: ${msg}`);
        return createToolFailureResult('golive.getDeploymentStatus', correlationId, { service: service ?? '*' }, err);
      }
    }
  );

  // --- golive.getRolloutHealth (READ) ---
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'golive.getRolloutHealth',
    'Evaluate the rollout health gate (updated/ready/available replicas) for a single service. Returns healthy=true only when the new ReplicaSet is fully rolled. READ-ONLY.',
    {
      service: z.string().describe('Service name (e.g. "korenet-api")'),
    },
    async ({ service }: { service: string }) => {
      const correlationId = uuidv4();
      try {
        const result = await readDeploymentRecords(
          `${ROLLOUT_HEALTH_PATH}?service=${encodeURIComponent(service)}`,
          service,
          correlationId
        );
        const match =
          result.deployments.find((d) => (d.service ?? d.name) === service);
        if (!match) {
          throw new Error(`no deployment record returned for service '${service}' (fail-closed)`);
        }
        const gate = evaluateHealthGate(match);
        log(correlationId, 'LOW', 'golive.getRolloutHealth', { service, healthy: gate.healthy });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                service,
                image: match.image,
                healthy: gate.healthy,
                reasons: gate.reasons,
                desiredReplicas: match.desiredReplicas,
                readyReplicas: match.readyReplicas,
                updatedReplicas: match.updatedReplicas,
                availableReplicas: match.availableReplicas,
                statusSource: result.statusSource,
                configuredSource: DEPLOYMENT_STATUS_SOURCE,
                correlationId,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `golive.getRolloutHealth failed: ${msg}`);
        return createToolFailureResult('golive.getRolloutHealth', correlationId, { service }, err);
      }
    }
  );

  // --- golive.proposeRolloutRunbook (PROPOSE, gated) ---
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'golive.proposeRolloutRunbook',
    'Build a health-gated rollout runbook PROPOSAL (image promote + auto-rollback on readiness failure). Returns a LICK-signed proposal and the exact confirmation phrase. This tool NEVER executes — a human must confirm via the runbook-executor with the returned phrase.',
    {
      service: z.string().describe('Target deployment (e.g. "korenet-infrastructure-fastapi")'),
      image: z.string().describe('Fully-qualified target image (registry/repo:tag)'),
      namespace: z.string().optional().describe('Kubernetes namespace (default "default")'),
      healthTimeoutSeconds: z
        .number()
        .int()
        .min(30)
        .max(1800)
        .optional()
        .describe('Rollout health-gate timeout before auto-rollback (default 180)'),
    },
    async ({
      service,
      image,
      namespace,
      healthTimeoutSeconds,
    }: {
      service: string;
      image: string;
      namespace?: string;
      healthTimeoutSeconds?: number;
    }) => {
      const correlationId = uuidv4();
      try {
        // Advisory-only: a proposal requires PNR to be armed (you should not
        // even plan a rollout onto a disarmed / killed platform). This keeps
        // the propose path consistent with the executor's own preflight.
        await pnrPreflight(correlationId);

        const ns = namespace ?? 'default';
        const timeout = healthTimeoutSeconds ?? 180;
        const runbookId = `RB-GOLIVE-ROLLOUT-${service.toUpperCase().replace(/[^A-Z0-9]/g, '-')}`;
        const parameters = {
          service,
          namespace: ns,
          image,
          strategy: 'health-gated-rolling',
          healthTimeoutSeconds: timeout,
          autoRollbackOnFailure: true,
          rollbackTo: 'previous-ready-replicaset',
        };
        const proposal = {
          runbookId,
          action: 'deployment.rollout',
          parameters,
          confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
          executor: 'runbook-executor',
          note:
            'This is a PROPOSAL only. mcp-golive-server does not execute rollouts. ' +
            'Supply the confirmationPhrase to the runbook-executor to run it. The runbook ' +
            'sets the image, watches rollout for healthTimeoutSeconds, and auto-rolls-back ' +
            'to the previous ready ReplicaSet if the readiness gate is not met.',
          correlationId,
        };
        const lick = lickSign(JSON.stringify(proposal));
        log(correlationId, 'MEDIUM', 'golive.proposeRolloutRunbook', { service, image, runbookId });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                ...proposal,
                lick: {
                  signature: lick.signature,
                  timestamp: lick.timestamp,
                  nonce: lick.nonce,
                },
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `golive.proposeRolloutRunbook failed: ${msg}`);
        return createToolFailureResult('golive.proposeRolloutRunbook', correlationId, { service, image }, err);
      }
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// MCP HTTP session handling (Streamable HTTP transport)
// ---------------------------------------------------------------------------

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) {
    return body.some(isInitializeRequestBody);
  }
  if (body === null || typeof body !== 'object') {
    return false;
  }
  return (body as { method?: unknown }).method === 'initialize';
}

export async function handleMcpHttpRequest(
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  // A single discovery read must not create a replica-local session.
  // Reject batches, notifications and tool calls on this narrow path.
  if (!sessionId && req.method === 'POST' && !Array.isArray(req.body) &&
      req.body?.jsonrpc === '2.0' && req.body.method === 'tools/list' &&
      typeof req.body.id === 'string' && req.body.id.length > 0 && req.body.id.length <= 128) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: undefined, enableJsonResponse: true,
    });
    try {
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
    } finally {
      await server.close();
    }
    return;
  }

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
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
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
    } catch (connectErr: unknown) {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({
        jsonrpc: '2.0',
        error: { code: -32603, message: 'Internal error: transport connect failed' },
        id: null,
      });
      return;
    }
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
  const raw = req.headers['accept'];
  const values = Array.isArray(raw) ? raw : raw ? [raw] : [];
  const normalized = values.map((v) => v.toLowerCase());
  if (
    normalized.some((v) => v.includes('application/json')) &&
    normalized.some((v) => v.includes('text/event-stream'))
  ) {
    return;
  }
  const merged = Array.from(
    new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream'])
  );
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

// ---------------------------------------------------------------------------
// Health endpoints
// ---------------------------------------------------------------------------

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

app.get(['/health', '/healthz'], (_req, res) => {
  res
    .status(200)
    .json({ status: 'ok', service: 'mcp-golive-server', timestamp: new Date().toISOString() });
});

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number; correlationId: string } | undefined;

app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    res.status(200).json({
      status: 'ready',
      service: 'mcp-golive-server',
      correlationId,
      cached: true,
      cachedAt: new Date(readyzCache.ts).toISOString(),
    });
    return;
  }
  try {
    // Exercise the same PNR gate that production tool calls use. When PNR
    // preflight is disabled, readiness is asserted on process liveness only.
    await pnrPreflight(correlationId);
    readyzCache = { ts: Date.now(), correlationId };
    res.status(200).json({ status: 'ready', service: 'mcp-golive-server', correlationId });
  } catch (err) {
    readyzCache = undefined;
    const msg = err instanceof Error ? err.message : String(err);
    res.status(503).json({ status: 'not ready', reason: msg, correlationId });
  }
});

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';

  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        ensureStreamableMcpAcceptHeader(req);
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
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
      `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}`
    );
  });

  log('startup', 'LOW', 'mcp-golive-server started (fail-closed)');
}

if (require.main === module) main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
