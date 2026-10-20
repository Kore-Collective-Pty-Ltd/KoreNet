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
import https from 'node:https';
import { readFileSync } from 'node:fs';
import { createToolFailureResult } from './toolFailureResult.js';
import { deploymentStatusSource } from './deploymentStatusSource.js';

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

// Deployment-status source: 'api' = KoreNet API only, 'k8s' = in-cluster
// Kubernetes API only, 'auto' = API first with k8s fallback. The fleet
// deployment-status endpoint was never implemented on the KoreNet API
// (ENOTFOUND/404), so 'k8s' is the honest default source of truth — the
// service account already holds cluster-scoped deployment read RBAC.
const DEPLOYMENT_STATUS_SOURCE = deploymentStatusSource(
  process.env['GOLIVE_DEPLOYMENT_STATUS_SOURCE']
);

// (namespace, deployment) -> the registered runbook-executor rollout runbook
// that owns that exact target. The executor rejects any runbookId that is not
// registered with a dispatcher, so proposals MUST reference an id from this
// map; unmapped targets produce a non-executable proposal.
import { REGISTERED_ROLLOUT_RUNBOOKS, createRedisRolloutTemplate } from './registeredRolloutRunbooks';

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

// ---------------------------------------------------------------------------
// Kubernetes in-cluster deployment status (authoritative source)
// ---------------------------------------------------------------------------

interface K8sDeploymentList {
  items?: K8sDeployment[];
}

interface K8sDeployment {
  metadata?: { name?: string; namespace?: string };
  spec?: {
    replicas?: number;
    template?: { spec?: { containers?: { image?: string }[] } };
  };
  status?: {
    readyReplicas?: number;
    updatedReplicas?: number;
    availableReplicas?: number;
  };
}

const K8S_TOKEN_PATH = '/var/run/secrets/kubernetes.io/serviceaccount/token';
const K8S_CA_PATH = '/var/run/secrets/kubernetes.io/serviceaccount/ca.crt';
const K8S_HOST = process.env['KUBERNETES_SERVICE_HOST'];
const K8S_PORT = process.env['KUBERNETES_SERVICE_PORT'] ?? '443';

function k8sGet<T>(path: string, correlationId: string): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    if (!K8S_HOST) {
      reject(new Error('not running in-cluster (KUBERNETES_SERVICE_HOST unset)'));
      return;
    }
    let token: string;
    let ca: Buffer;
    try {
      token = readFileSync(K8S_TOKEN_PATH, 'utf8').trim();
      ca = readFileSync(K8S_CA_PATH);
    } catch {
      reject(new Error('service-account token/ca not mounted (fail-closed)'));
      return;
    }
    const req = https.request(
      {
        host: K8S_HOST,
        port: Number(K8S_PORT),
        path,
        method: 'GET',
        ca,
        timeout: 15_000,
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: 'application/json',
          'x-correlation-id': correlationId,
        },
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c) => chunks.push(c as Buffer));
        res.on('end', () => {
          const body = Buffer.concat(chunks).toString('utf8');
          if ((res.statusCode ?? 500) >= 400) {
            reject(
              new Error(`k8s API ${res.statusCode} for ${path}: ${body.slice(0, 256)}`)
            );
            return;
          }
          try {
            resolve(JSON.parse(body) as T);
          } catch {
            reject(new Error(`k8s API returned non-JSON for ${path}`));
          }
        });
      }
    );
    req.on('timeout', () => req.destroy(new Error(`k8s API timeout for ${path}`)));
    req.on('error', reject);
    req.end();
  });
}

function toDeploymentRecord(d: K8sDeployment): DeploymentRecord {
  const name = d.metadata?.name ?? '';
  return {
    service: name,
    name,
    namespace: d.metadata?.namespace,
    image: d.spec?.template?.spec?.containers?.[0]?.image,
    desiredReplicas: d.spec?.replicas ?? 0,
    readyReplicas: d.status?.readyReplicas ?? 0,
    updatedReplicas: d.status?.updatedReplicas ?? 0,
    availableReplicas: d.status?.availableReplicas ?? 0,
  };
}

async function k8sDeploymentRecords(correlationId: string): Promise<DeploymentRecord[]> {
  const list = await k8sGet<K8sDeploymentList>('/apis/apps/v1/deployments', correlationId);
  return (list.items ?? []).map(toDeploymentRecord);
}

function normalizeApiDeployments(
  raw: { deployments?: DeploymentRecord[] } | DeploymentRecord[]
): DeploymentRecord[] {
  return Array.isArray(raw) ? raw : raw.deployments ?? [];
}

/**
 * Fetch deployment records from the configured source. 'k8s' reads the
 * in-cluster Kubernetes API directly (authoritative — the KoreNet API
 * fleet/deployments endpoint is not implemented). 'auto' tries the API when a
 * base URL is configured and falls back to Kubernetes on any failure; 'api'
 * uses the API only (fail-closed if unreachable).
 */
async function listDeploymentRecords(
  path: string,
  correlationId: string
): Promise<DeploymentRecord[]> {
  if (DEPLOYMENT_STATUS_SOURCE === 'api') {
    return normalizeApiDeployments(await koreGet(path, correlationId));
  }
  if (DEPLOYMENT_STATUS_SOURCE === 'auto' && KORENET_API_BASE_URL) {
    try {
      return normalizeApiDeployments(await koreGet(path, correlationId));
    } catch (err) {
      log(correlationId, 'MEDIUM', 'KoreNet API deployment status unavailable; falling back to in-cluster Kubernetes source', {
        error: err instanceof Error ? err.message : String(err),
      });
    }
  }
  return k8sDeploymentRecords(correlationId);
}

function filterDeploymentsByService(
  deployments: DeploymentRecord[],
  service?: string
): DeploymentRecord[] {
  if (!service) return deployments;
  return deployments.filter(
    (d) =>
      (d.service ?? d.name) === service ||
      d.name === service ||
      `${d.namespace ?? ''}/${d.name ?? ''}` === service
  );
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
        const deployments = filterDeploymentsByService(
          await listDeploymentRecords(path, correlationId),
          service
        );
        const enriched = deployments.map((d) => ({ ...d, healthGate: evaluateHealthGate(d) }));
        log(correlationId, 'LOW', 'golive.getDeploymentStatus', {
          service: service ?? '*',
          count: enriched.length,
        });
        return {
          content: [
            { type: 'text', text: JSON.stringify({ deployments: enriched, correlationId }) },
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
        const deployments = filterDeploymentsByService(
          await listDeploymentRecords(
            `${ROLLOUT_HEALTH_PATH}?service=${encodeURIComponent(service)}`,
            correlationId
          ),
          service
        );
        const match =
          deployments.find((d) => (d.service ?? d.name) === service) ?? deployments[0];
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
        // The executor dispatches only runbookIds registered in its own
        // registry — a synthesized RB-GOLIVE-* id has no dispatcher and would
        // fail with "No dispatcher for runbookId". Map the (namespace, service)
        // to the registered rollout runbook that owns that exact target.
        const registered = REGISTERED_ROLLOUT_RUNBOOKS[`${ns}/${service}`];
        if (!registered) {
          const proposal = {
            runbookId: null,
            action: 'deployment.rollout',
            executable: false,
            service,
            namespace: ns,
            image,
            confirmationPhrase: null,
            executor: 'runbook-executor',
            note:
              'No registered runbook-executor dispatcher exists for this namespace/deployment. ' +
              'A confirmation phrase against a synthesized RB-GOLIVE-* id would be rejected with ' +
              '"No dispatcher for runbookId". Register a fixed-target rollout runbook in the ' +
              'executor registry for this deployment first, then re-propose.',
            correlationId,
          };
          const lick = lickSign(JSON.stringify(proposal));
          log(correlationId, 'MEDIUM', 'golive.proposeRolloutRunbook (unregistered target)', { service, namespace: ns });
          return {
            content: [
              {
                type: 'text',
                text: JSON.stringify({ ...proposal, lick: { signature: lick.signature, timestamp: lick.timestamp, nonce: lick.nonce } }),
              },
            ],
          };
        }
        const runbookId = registered.runbookId;
        if (registered.maximumHealthTimeoutSeconds && timeout > registered.maximumHealthTimeoutSeconds) {
          throw new Error('Requested health timeout exceeds the registered target rollback budget');
        }
        let rollbackImage =
          '<required: immutable digest of the currently-running image, attested by a Ready pod imageID>';
        if (registered.migrationSha256) {
          const baseline = filterDeploymentsByService(
            await listDeploymentRecords(
              `${DEPLOYMENT_STATUS_PATH}?service=${encodeURIComponent(service)}`, correlationId
            ), service
          ).filter((deployment) => deployment.namespace === ns);
          const imagePattern = /^korenetsacr\.azurecr\.io\/koreone-chip@sha256:[a-f0-9]{64}$/;
          if (baseline.length !== 1 || !evaluateHealthGate(baseline[0]).healthy
            || typeof baseline[0].image !== 'string' || !imagePattern.test(baseline[0].image)
            || !imagePattern.test(image)) {
            throw new Error('Chip proposal requires exact immutable target and healthy rollback baseline images');
          }
          rollbackImage = baseline[0].image;
        }
        const redisTemplate = registered.parameterProfile === 'redis-mcp'
          ? createRedisRolloutTemplate(image) : undefined;
        const parameters = redisTemplate?.parameters ?? {
          image,
          ...(registered.migrationSha256 ? {
            migrationSha256: [...registered.migrationSha256],
            allowEmptyStore: false,
          } : {}),
          rollbackImage,
          executionIntentObject: {
            runbookId,
            requestedAction: registered.requestedAction,
            verificationOnly: false,
            intent:
              'Health-gated rollout proposed by golive.proposeRolloutRunbook; auto-rollback on failure',
          },
          execute: true,
          proposedStrategy: 'health-gated-rolling',
          proposedHealthTimeoutSeconds: timeout,
        };
        const proposal = {
          runbookId,
          action: 'deployment.rollout',
          executable: redisTemplate?.executable ?? true,
          parameters,
          confirmationPhrase: redisTemplate ? null : `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
          executor: 'runbook-executor',
          note: redisTemplate?.note ??
            'This is a PROPOSAL only. mcp-golive-server does not execute rollouts. ' +
            'Fill parameters.rollbackImage with the digest currently attested by a Ready pod, ' +
            'sign an approval envelope over the exact final parameters, then supply the ' +
            'confirmationPhrase to the runbook-executor. The runbook sets the image, watches ' +
            'rollout for healthTimeoutSeconds, and auto-rolls-back on readiness failure.',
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

async function handleMcpHttpRequest(
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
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

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
