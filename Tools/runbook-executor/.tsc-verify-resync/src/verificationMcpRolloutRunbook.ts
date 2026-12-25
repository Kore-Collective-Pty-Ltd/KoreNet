import { createHash } from 'node:crypto';
import { z } from 'zod';
import { runAsyncProcess, type AsyncProcessResult } from './asyncProcess';

export const MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID = 'RB-MCP-VERIFICATION-ROLLOUT-001';
const NAMESPACE = 'korenet-copilot';
const NAME = 'mcp-verification';
const IMAGE = /^korenetsacr\.azurecr\.io\/mcp\/verification@sha256:[a-f0-9]{64}$/;
const Parameters = z.object({
  image: z.string().regex(IMAGE),
  rollbackImage: z.string().regex(IMAGE),
  sourceCommit: z.string().regex(/^[a-f0-9]{40}$/),
  expectedUid: z.string().uuid(),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
  rollbackOnFailure: z.literal(true),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID),
    requestedAction: z.literal('ROLLOUT_MCP_VERIFICATION'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(false),
  }).strict(),
}).strict();

const Deployment = z.object({
  metadata: z.object({ uid: z.string(), generation: z.number() }),
  spec: z.object({
    replicas: z.number().int().positive(),
    template: z.object({ spec: z.object({
      containers: z.array(z.object({ name: z.string(), image: z.string() }).passthrough()),
    }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({
    observedGeneration: z.number().optional(), updatedReplicas: z.number().optional(),
    readyReplicas: z.number().optional(), availableReplicas: z.number().optional(),
  }).passthrough(),
});
type DeploymentRecord = z.infer<typeof Deployment>;
export type VerificationRolloutPort = {
  run: (args: string[]) => Promise<AsyncProcessResult>;
  readiness: () => Promise<boolean>;
};
export type VerificationRolloutResult = AsyncProcessResult & {
  rollback: 'NOT_ATTEMPTED' | 'VERIFIED' | 'FAILED' | 'REFUSED_DRIFT';
};

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value !== null && typeof value === 'object') {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${canonical(record[key])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

export function verificationSpecHash(spec: unknown): string {
  return createHash('sha256').update(canonical(spec)).digest('hex');
}

function defaultPort(correlationId: string): VerificationRolloutPort {
  return {
    run: (args) => runAsyncProcess('kubectl', ['--context', 'akskoreneet', '-n', NAMESPACE, ...args], {
      cwd: process.env['REPO_ROOT'] ?? process.cwd(), env: process.env,
      timeoutMs: args.includes('rollout') ? 620_000 : 60_000,
      stdoutMaximumLength: 4 * 1024 * 1024,
    }),
    readiness: async () => {
      const response = await fetch('https://mcp-verification.korenet.cloud/readyz', {
        redirect: 'error', signal: AbortSignal.timeout(20_000),
        headers: { 'x-correlation-id': correlationId },
      });
      if (!response.ok) return false;
      const body = await response.json() as Record<string, unknown>;
      return body['status'] === 'ready' && body['service'] === 'mcp-verification-server';
    },
  };
}

async function command(port: VerificationRolloutPort, args: string[]): Promise<string> {
  const result = await port.run(args);
  if (result.status !== 'COMPLETED' || result.exitCode !== 0) throw new Error('KUBERNETES_OPERATION_FAILED');
  return result.stdoutTail;
}

async function deployment(port: VerificationRolloutPort): Promise<DeploymentRecord> {
  return Deployment.parse(JSON.parse(await command(port, ['get', 'deployment', NAME, '-o', 'json'])));
}

const Owner = z.object({ uid: z.string(), kind: z.string(), controller: z.boolean().optional() });
const ReplicaSets = z.object({ items: z.array(z.object({ metadata: z.object({
  uid: z.string(), ownerReferences: z.array(Owner).default([]),
}) })) });
const Pods = z.object({ items: z.array(z.object({
  metadata: z.object({ deletionTimestamp: z.string().nullable().optional(), ownerReferences: z.array(Owner).default([]) }),
  status: z.object({
    conditions: z.array(z.object({ type: z.string(), status: z.string() })).default([]),
    containerStatuses: z.array(z.object({ name: z.string(), ready: z.boolean(), imageID: z.string().optional() })).default([]),
  }).default({}),
})) });

async function attest(port: VerificationRolloutPort, current: DeploymentRecord, image: string): Promise<void> {
  if (current.status.observedGeneration !== current.metadata.generation
    || current.status.updatedReplicas !== current.spec.replicas
    || current.status.readyReplicas !== current.spec.replicas
    || current.status.availableReplicas !== current.spec.replicas) throw new Error('ROLLOUT_NOT_CONVERGED');
  const sets = ReplicaSets.parse(JSON.parse(await command(port, ['get', 'replicasets', '-o', 'json'])));
  const owned = new Set(sets.items.filter((entry) => entry.metadata.ownerReferences.some((owner) =>
    owner.kind === 'Deployment' && owner.controller === true && owner.uid === current.metadata.uid)).map((entry) => entry.metadata.uid));
  const pods = Pods.parse(JSON.parse(await command(port, ['get', 'pods', '-o', 'json'])));
  const active = pods.items.filter((pod) => !pod.metadata.deletionTimestamp && pod.metadata.ownerReferences.some((owner) =>
    owner.kind === 'ReplicaSet' && owner.controller === true && owned.has(owner.uid)));
  if (active.length !== current.spec.replicas || active.some((pod) =>
    !pod.status.conditions.some((condition) => condition.type === 'Ready' && condition.status === 'True')
    || !pod.status.containerStatuses.some((container) => container.name === NAME && container.ready
      && container.imageID?.replace(/^docker-pullable:\/\//, '') === image))) throw new Error('OWNED_POD_DIGEST_MISMATCH');
  if (!await port.readiness()) throw new Error('READINESS_FAILED');
}

function patchArgs(uid: string, before: DeploymentRecord['spec'], after: DeploymentRecord['spec'], dryRun: boolean): string[] {
  const changes = [{ op: 'test', path: '/metadata/uid', value: uid },
    { op: 'test', path: '/spec', value: before }, { op: 'replace', path: '/spec', value: after }];
  return ['patch', 'deployment', NAME, '--type=json', '-p', JSON.stringify(changes),
    ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json'];
}

export async function dispatchVerificationMcpRolloutRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, suppliedPort?: VerificationRolloutPort,
): Promise<VerificationRolloutResult> {
  let rollback: VerificationRolloutResult['rollback'] = 'NOT_ATTEMPTED';
  const finish = (status: 'COMPLETED' | 'FAILED', stage: string): VerificationRolloutResult => ({
    status, exitCode: status === 'COMPLETED' ? 0 : 2, rollback,
    stdoutTail: JSON.stringify({ correlationId, runbookId, stage, rollback, namespace: NAMESPACE, deployment: NAME }),
    stderrTail: status === 'FAILED' ? stage : '',
  });
  const parsed = Parameters.safeParse(parameters);
  if (runbookId !== MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID
    || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID}`
    || !z.string().uuid().safeParse(correlationId).success || !parsed.success) return finish('FAILED', 'INVALID_REQUEST');
  const request = parsed.data;
  if (request.image === request.rollbackImage) return finish('FAILED', 'IDENTICAL_IMAGES');
  const port = suppliedPort ?? defaultPort(correlationId);
  let baseline: DeploymentRecord | undefined;
  let targetSpec: DeploymentRecord['spec'] | undefined;
  let attempted = false;
  let stage = 'BASELINE';
  try {
    baseline = await deployment(port);
    if (baseline.metadata.uid !== request.expectedUid || verificationSpecHash(baseline.spec) !== request.expectedSpecSha256) {
      return finish('FAILED', 'BASELINE_DRIFT');
    }
    const indexes = baseline.spec.template.spec.containers.flatMap((container, index) => container.name === NAME ? [index] : []);
    if (indexes.length !== 1) return finish('FAILED', 'CONTAINER_MISMATCH');
    await attest(port, baseline, request.rollbackImage);
    targetSpec = structuredClone(baseline.spec);
    targetSpec.template.spec.containers[indexes[0]!]!.image = request.image;
    stage = 'SERVER_DRY_RUN';
    await command(port, patchArgs(request.expectedUid, baseline.spec, targetSpec, true));
    if (!request.execute) return finish('COMPLETED', 'PLAN_ONLY');
    stage = 'APPLY';
    attempted = true;
    await command(port, patchArgs(request.expectedUid, baseline.spec, targetSpec, false));
    stage = 'VERIFY';
    await command(port, ['rollout', 'status', `deployment/${NAME}`, '--timeout=600s']);
    const observed = await deployment(port);
    if (observed.metadata.uid !== request.expectedUid || verificationSpecHash(observed.spec) !== verificationSpecHash(targetSpec)) throw new Error('TARGET_SPEC_DRIFT');
    await attest(port, observed, request.image);
    return finish('COMPLETED', 'APPLIED_AND_VERIFIED');
  } catch {
    if (attempted && baseline && targetSpec) {
      rollback = 'FAILED';
      try {
        const current = await deployment(port);
        if (current.metadata.uid !== request.expectedUid) {
          rollback = 'REFUSED_DRIFT';
        } else if (verificationSpecHash(current.spec) === verificationSpecHash(baseline.spec)) {
          await attest(port, current, request.rollbackImage);
          rollback = 'VERIFIED';
        } else if (verificationSpecHash(current.spec) !== verificationSpecHash(targetSpec)) {
          rollback = 'REFUSED_DRIFT';
        } else {
          const restored = structuredClone(baseline.spec);
          restored.template.spec.containers.find((container) => container.name === NAME)!.image = request.rollbackImage;
          await command(port, patchArgs(request.expectedUid, current.spec, restored, false));
          await command(port, ['rollout', 'status', `deployment/${NAME}`, '--timeout=600s']);
          const recovery = await deployment(port);
          if (recovery.metadata.uid !== request.expectedUid || verificationSpecHash(recovery.spec) !== verificationSpecHash(restored)) throw new Error('RESTORATION_DRIFT');
          await attest(port, recovery, request.rollbackImage);
          rollback = 'VERIFIED';
        }
      } catch { rollback = 'FAILED'; }
    }
    return finish('FAILED', stage);
  }
}
