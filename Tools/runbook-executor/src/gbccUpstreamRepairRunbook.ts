import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

export const GBCC_UPSTREAM_REPAIR_ID = 'RB-GBCC-MCP-UPSTREAM-REPAIR-001';
export const GBCC_PREVIOUS_URL = 'http://gbcc-transactionflow.default.svc.cluster.local:8080';
export const GBCC_DESIRED_URL = 'http://korenet-akskoreneet-gbcc-transactionflow.korenet.svc.cluster.local:80';
export const gbccUpstreamParametersSchema = z.object({
  expectedDeploymentUid: z.string().uuid(),
  expectedGeneration: z.number().int().positive(),
  expectedResourceVersion: z.string().regex(/^[0-9]+$/),
  expectedCurrentImage: z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/gbcc(?::[A-Za-z0-9_.-]+)?@sha256:[a-f0-9]{64}$/),
  sourceSha: z.string().regex(/^[a-f0-9]{40}$/),
  verificationReceiptSha256: z.string().regex(/^[a-f0-9]{64}$/),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(GBCC_UPSTREAM_REPAIR_ID),
    requestedAction: z.literal('REPAIR_GBCC_MCP_UPSTREAM'),
    movesMoney: z.literal(false),
    setsCustomerVisible: z.literal(true),
  }).strict(),
}).strict();
export type GbccUpstreamParameters = z.infer<typeof gbccUpstreamParametersSchema>;
const deploymentSchema = z.object({
  metadata: z.object({
    name: z.literal('mcp-gbcc'), namespace: z.literal('korenet-copilot'),
    uid: z.string().uuid(), resourceVersion: z.string().regex(/^[0-9]+$/),
    generation: z.number().int().positive(),
    labels: z.record(z.string()).optional(), annotations: z.record(z.string()).optional(),
    deletionTimestamp: z.string().nullish(),
  }).passthrough(),
  spec: z.object({
    replicas: z.number().int().positive(),
    template: z.object({ spec: z.object({ containers: z.array(z.object({
      name: z.string(), image: z.string(),
      env: z.array(z.object({ name: z.string(), value: z.string().optional(), valueFrom: z.unknown().optional() }).passthrough()).optional(),
    }).passthrough()).min(1) }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({
    observedGeneration: z.number().int(), replicas: z.number().int(),
    readyReplicas: z.number().int(), updatedReplicas: z.number().int(), availableReplicas: z.number().int(),
  }).passthrough(),
}).passthrough();
type Deployment = z.infer<typeof deploymentSchema>;
export type GbccPatchOperation = { op: 'test' | 'replace'; path: string; value: unknown };
export interface GbccRepairClients {
  authorize(parameters: GbccUpstreamParameters, correlationId: string): Promise<void>;
  readDeployment(): Promise<unknown>;
  verifyBackend(): Promise<void>;
  verifyMcpDashboard(): Promise<void>;
  verifyAuditSink(): Promise<void>;
  patchDeployment(operations: GbccPatchOperation[]): Promise<void>;
  waitForRollout(): Promise<void>;
  audit(event: { runbookId: string; correlationId: string; status: string }): Promise<void>;
}

function target(document: Deployment) {
  if (document.metadata.deletionTimestamp || document.metadata.annotations?.['argocd.argoproj.io/tracking-id'] ||
      document.metadata.annotations?.['argocd.argoproj.io/instance'] || document.metadata.labels?.['argocd.argoproj.io/instance']) {
    throw new Error('GBCC_TARGET_OWNERSHIP_REJECTED');
  }
  const containers = document.spec.template.spec.containers;
  if (new Set(containers.map(container => container.name)).size !== containers.length) throw new Error('GBCC_AMBIGUOUS_CONTAINER');
  const containerIndex = containers.findIndex(container => container.name === 'mcp-gbcc');
  if (containerIndex < 0) throw new Error('GBCC_CONTAINER_MISSING');
  const container = containers[containerIndex];
  const environment = container.env ?? [];
  if (new Set(environment.map(entry => entry.name)).size !== environment.length) throw new Error('GBCC_AMBIGUOUS_ENVIRONMENT');
  const envIndex = environment.findIndex(entry => entry.name === 'GBCC_API_URL');
  const entry = environment[envIndex];
  if (!entry || entry.valueFrom !== undefined || ![GBCC_PREVIOUS_URL, GBCC_DESIRED_URL].includes(entry.value ?? '')) {
    throw new Error('GBCC_UPSTREAM_REJECTED');
  }
  return { image: container.image, url: entry.value, path: `/spec/template/spec/containers/${containerIndex}/env/${envIndex}/value` };
}

function healthy(document: Deployment): void {
  const replicas = document.spec.replicas;
  if (document.status.observedGeneration !== document.metadata.generation ||
      [document.status.replicas, document.status.readyReplicas, document.status.updatedReplicas, document.status.availableReplicas]
        .some(value => value !== replicas)) throw new Error('GBCC_ROLLOUT_UNHEALTHY');
}

function patch(document: Deployment, path: string, value: string): GbccPatchOperation[] {
  return [
    { op: 'test', path: '/metadata/uid', value: document.metadata.uid },
    { op: 'test', path: '/metadata/resourceVersion', value: document.metadata.resourceVersion },
    { op: 'test', path: '/metadata/generation', value: document.metadata.generation },
    { op: 'test', path: '/spec', value: document.spec },
    { op: 'replace', path, value },
  ];
}

async function executeGbccRepair(
  input: unknown, correlationId: string, clients: GbccRepairClients,
): Promise<{ mode: 'DRY_RUN' | 'EXECUTE'; changed: boolean }> {
  z.string().uuid().parse(correlationId);
  const parameters = gbccUpstreamParametersSchema.parse(input);
  const audit = (status: string) => clients.audit({ runbookId: GBCC_UPSTREAM_REPAIR_ID, correlationId, status });
  if (parameters.execute) await clients.authorize(parameters, correlationId);
  const before = deploymentSchema.parse(await clients.readDeployment());
  const selected = target(before);
  if (before.metadata.uid !== parameters.expectedDeploymentUid || before.metadata.generation !== parameters.expectedGeneration ||
      before.metadata.resourceVersion !== parameters.expectedResourceVersion || selected.image !== parameters.expectedCurrentImage) {
    throw new Error('GBCC_BASELINE_CHANGED');
  }
  healthy(before);
  await clients.verifyBackend();
  if (!parameters.execute) return { mode: 'DRY_RUN', changed: false };
  await clients.verifyAuditSink();
  if (selected.url === GBCC_DESIRED_URL) {
    await clients.verifyMcpDashboard();
    await audit('VERIFIED_ALREADY_DESIRED');
    return { mode: 'EXECUTE', changed: false };
  }
  const desired = deploymentSchema.parse(before);
  const desiredTarget = desired.spec.template.spec.containers.find(container => container.name === 'mcp-gbcc');
  const desiredEntry = desiredTarget?.env?.find(entry => entry.name === 'GBCC_API_URL');
  if (!desiredEntry) throw new Error('GBCC_ENVIRONMENT_MISSING');
  desiredEntry.value = GBCC_DESIRED_URL;
  const requireApplied = (current: Deployment): void => {
    target(current);
    if (current.metadata.uid !== before.metadata.uid || current.metadata.generation !== before.metadata.generation + 1 ||
        !isDeepStrictEqual(current.spec, desired.spec)) throw new Error('GBCC_CONCURRENT_CHANGE_RECONCILE');
  };
  await audit('PATCH_PLANNED');
  await clients.authorize(parameters, correlationId);
  try {
    await clients.patchDeployment(patch(before, selected.path, GBCC_DESIRED_URL));
  } catch {
    await audit('PATCH_OUTCOME_RECONCILIATION_REQUIRED');
    const observed = deploymentSchema.parse(await clients.readDeployment());
    requireApplied(observed);
  }
  try {
    requireApplied(deploymentSchema.parse(await clients.readDeployment()));
    await clients.waitForRollout();
    const after = deploymentSchema.parse(await clients.readDeployment());
    requireApplied(after);
    healthy(after);
    await clients.verifyMcpDashboard();
    await audit('VERIFIED');
    return { mode: 'EXECUTE', changed: true };
  } catch {
    await audit('VERIFICATION_FAILED');
    const current = deploymentSchema.parse(await clients.readDeployment());
    requireApplied(current);
    await clients.authorize(parameters, correlationId);
    await audit('ROLLBACK_PLANNED');
    try {
      await clients.patchDeployment(patch(current, selected.path, GBCC_PREVIOUS_URL));
    } catch {
      await audit('ROLLBACK_OUTCOME_RECONCILIATION_REQUIRED');
      throw new Error('GBCC_ROLLBACK_OUTCOME_UNKNOWN');
    }
    await clients.waitForRollout();
    const restored = deploymentSchema.parse(await clients.readDeployment());
    target(restored);
    if (restored.metadata.uid !== before.metadata.uid || restored.metadata.generation !== current.metadata.generation + 1 ||
        !isDeepStrictEqual(restored.spec, before.spec)) throw new Error('GBCC_ROLLBACK_RECONCILIATION_REQUIRED');
    healthy(restored);
    await audit('CONFIGURATION_RESTORED_SERVICE_NOT_CERTIFIED');
    throw new Error('GBCC_VERIFICATION_FAILED_CONFIGURATION_RESTORED');
  }
}

export async function repairGbccUpstream(input: unknown, correlationId: string, clients: GbccRepairClients) {
  try {
    return await executeGbccRepair(input, correlationId, clients);
  } catch (error) {
    if (input && typeof input === 'object' && 'execute' in input && input.execute === true) {
      try {
        await clients.audit({ runbookId: GBCC_UPSTREAM_REPAIR_ID, correlationId, status: 'FAILED_OR_RECONCILIATION_REQUIRED' });
      } catch (auditError) {
        throw new AggregateError([error, auditError], 'GBCC_FAILURE_AND_AUDIT_FAILURE');
      }
    }
    throw error;
  }
}