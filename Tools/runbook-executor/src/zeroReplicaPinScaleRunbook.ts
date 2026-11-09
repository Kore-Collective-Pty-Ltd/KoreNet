import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

export const ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID = 'RB-ZERO-REPLICA-PIN-SCALE-001';
export const ZERO_REPLICA_PIN_SCALE_DISABLE_ENV = 'RUNBOOK_DISABLE_ZERO_REPLICA_PIN_SCALE_001';
const sourceSha = 'ee5a14451874025a5eaddde967353f1d181fba00';
const registry = 'korenetsacr.azurecr.io/';
export const ZERO_REPLICA_TARGETS = {
  'orchestrator': ['default', 'koreorchestrator', 'koreorchestrator', 'kore-orchestrator', 'a1065265ffa50a85e9dc4be86b2efa15774a4062efe08e6a553d63088a760e2b'],
  'benjii-dashboard': ['korenet', 'benjii-dashboard', 'benjii-dashboard', 'korenet/benjii-dashboard', 'f09556e750af6018a42dd967500fc8636846a4cbbab2c9a9461208d339c760c6'],
  'dex-dashboard': ['korenet', 'dex-dashboard', 'dex-dashboard', 'dex-dashboard', '0fc4d1b63ccc854b7dce8a9d8aaec0e80f5e0a99167f48d8ecc275da35b017a1'],
  'dex2': ['korenet', 'dex2', 'dex2', 'dex-dashboard', '0fc4d1b63ccc854b7dce8a9d8aaec0e80f5e0a99167f48d8ecc275da35b017a1'],
  'international-receptors': ['korenet', 'international-receptors', 'international-receptors', 'international-receptors', '2c59eab8dcae69f96c276762dde9f2cf480ccad8a9f4d5ebe642bc6771c2f1b3'],
  'korechain-api': ['korenet', 'korechain-api', 'korechain-api', 'korechain-api', '5302b89f178538c400164a2f95ab59b4eb18f8dadb3a7dca9ebc0d4dfcda696b'],
  'atomic-settlement': ['korenet', 'korenet-akskoreneet-atomic-settlement-service', 'atomic-settlement-service', 'atomic-settlement-service', '415deac984a0d1ca86adad0a76e044a28a7dcfd398e55c61d7e354e55a5fc830'],
  'deployment-orchestrator': ['korenet', 'korenet-akskoreneet-deployment-orchestrator', 'deployment-orchestrator', 'deploymentorchestrator', '1d74806814222dd2c604b947249ddc06afd8e4a0e255b6c9ef186d078e775c90'],
  'koretradex': ['korenet', 'korenet-akskoreneet-koretradex', 'koretradex', 'koretradex', '933754385c4618cdfca14955eb615f33f2a1a34d108f6b5584c65fbfdb656717'],
  'moneysupply': ['korenet', 'korenet-akskoreneet-moneysupply', 'moneysupply', 'moneysupply', 'b0353dcc71edb03aa5f482396b5d8eb8ce3e86eba7a1b253afdcb198246eaed0'],
  'pre-genesis-readiness': ['korenet', 'korenet-akskoreneet-pre-genesis-readiness', 'pre-genesis-readiness', 'korenet/pre-genesis-readiness', 'ae4f8e433eb771e1cb230c8b017cb3e53a4feed6222059eccbed85f5f0925412'],
} as const;
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const parametersSchema = z.object({
  target: z.enum(Object.keys(ZERO_REPLICA_TARGETS) as [keyof typeof ZERO_REPLICA_TARGETS, ...(keyof typeof ZERO_REPLICA_TARGETS)[]]),
  tenantId: z.string().uuid(), expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^[0-9]{1,30}$/), expectedSpecSha256: digest,
  execute: z.boolean().default(false), evidenceCorrelationId: z.string().uuid().optional(),
  preflightEvidenceSha256: digest.optional(),
  executionIntentObject: z.object({
    runbookId: z.literal(ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID),
    requestedAction: z.literal('PIN_AND_SCALE_REVIEWED_ZERO_REPLICA_TARGET'),
    movesMoney: z.literal(false), verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const deploymentSchema = z.object({
  metadata: z.object({ uid: z.string().uuid(), resourceVersion: z.string(), generation: z.number().int() }),
  spec: z.object({
    replicas: z.number().int(),
    selector: z.object({ matchLabels: z.record(z.string()).refine(value => Object.keys(value).length > 0) }),
    template: z.object({ metadata: z.record(z.unknown()).optional(), spec: z.object({
      containers: z.array(z.object({ name: z.string(), image: z.string() }).passthrough()).min(1),
    }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({ observedGeneration: z.number().optional(), replicas: z.number().optional(),
    updatedReplicas: z.number().optional(), readyReplicas: z.number().optional(), availableReplicas: z.number().optional() }).optional(),
});
const evidenceSchema = z.object({
  schemaVersion: z.literal(1), tenantId: z.string().uuid(), target: z.string(),
  deploymentUid: z.string().uuid(), deploymentSpecSha256: digest, image: z.string(),
  sourceSha: z.literal(sourceSha), reviewedBy: z.string().min(1).max(200),
  issuedAt: z.string().datetime({ offset: true }), expiresAt: z.string().datetime({ offset: true }),
  configurationVerified: z.literal(true), persistenceVerified: z.literal(true),
  authenticationVerified: z.literal(true), functionalReadinessVerified: z.literal(true),
  startupReviewComplete: z.literal(true), startsFinancialExecution: z.literal(false),
}).strict();
type Deployment = z.infer<typeof deploymentSchema>;
type Template = Deployment['spec']['template'];
export type ZeroReplicaDependencies = {
  tenantId: string;
  readArtifact: (correlationId: string, name: string) => Promise<Buffer | null>;
};
type Result = { status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string };

export async function dispatchZeroReplicaPinScaleRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, dependencies: ZeroReplicaDependencies,
): Promise<Result> {
  const fail = (reason: string): Result => ({ status: 'FAILED', exitCode: 1,
    stdoutTail: JSON.stringify({ correlationId, runbookId }), stderrTail: reason });
  const parsed = parametersSchema.safeParse(parameters);
  if (runbookId !== ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success
    || !parsed.success) return fail('Invalid bounded activation request');
  const plan = parsed.data;
  if (plan.tenantId !== dependencies.tenantId) return fail('Tenant mismatch');
  if (plan.execute && (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`
    || process.env[ZERO_REPLICA_PIN_SCALE_DISABLE_ENV] !== 'false')) return fail('Execution disabled or confirmation mismatch');
  const [namespace, deployment, containerName, repository, sha256] = ZERO_REPLICA_TARGETS[plan.target];
  const image = `${registry}${repository}@sha256:${sha256}`;
  const run = (args: string[], timeout = 60_000): string => {
    const result = spawnSync('kubectl', ['--context', 'akskoreneet', '-n', namespace, ...args], {
      encoding: 'utf8', timeout, maxBuffer: 4 * 1024 * 1024,
      env: { ...process.env, KORENET_CORRELATION_ID: correlationId, KORENET_RUNBOOK_ID: runbookId },
    });
    if (result.error || result.status !== 0) throw new Error(`kubectl ${args[0]} ${args[1]} failed`);
    return String(result.stdout ?? '');
  };
  const read = (): Deployment => deploymentSchema.parse(JSON.parse(run(['get', 'deployment', deployment, '-o', 'json'])));
  const patch = (current: Deployment, template: Template, replicas: number, dryRun = false) => run([
    'patch', 'deployment', deployment, '--type=json', '--patch', JSON.stringify([
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: '/spec/replicas', value: current.spec.replicas },
      { op: 'test', path: '/spec/template', value: current.spec.template },
      { op: 'replace', path: '/spec/template', value: template },
      { op: 'replace', path: '/spec/replicas', value: replicas },
    ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name',
  ]);
  let previous: Deployment | undefined;
  let proposed: Template | undefined;
  let attempted = false;
  try {
    previous = read();
    if (previous.metadata.uid !== plan.expectedDeploymentUid
      || previous.metadata.resourceVersion !== plan.expectedResourceVersion
      || hashApprovalParameters(previous.spec) !== plan.expectedSpecSha256
      || previous.spec.replicas !== 0) return fail('Deployment identity/spec/zero-replica baseline drift');
    proposed = JSON.parse(JSON.stringify(previous.spec.template)) as Template;
    const container = proposed.spec.containers.find(value => value.name === containerName);
    if (!container) return fail('Fixed container missing');
    container.image = image;
    const metadata = proposed.metadata ?? {};
    const annotations = metadata['annotations'];
    if (annotations !== undefined && (annotations === null || typeof annotations !== 'object' || Array.isArray(annotations))) {
      return fail('Invalid template annotations');
    }
    proposed.metadata = { ...metadata, annotations: { ...annotations as Record<string, unknown>,
      'korenet.cloud/zero-activation-id': correlationId } };
    if (plan.execute) {
      if (!plan.evidenceCorrelationId || !plan.preflightEvidenceSha256) return fail('Reviewed preflight evidence required');
      let bytes: Buffer | null;
      try {
        bytes = await dependencies.readArtifact(plan.evidenceCorrelationId, 'zero-replica-preflight.json');
      } catch {
        return fail('Preflight artifact read failed; review the correlated executor audit');
      }
      if (!bytes || bytes.length > 65536 || createHash('sha256').update(bytes).digest('hex') !== plan.preflightEvidenceSha256) {
        return fail('Preflight artifact missing or hash mismatch');
      }
      const evidence = evidenceSchema.parse(JSON.parse(bytes.toString('utf8')));
      const issued = Date.parse(evidence.issuedAt), expires = Date.parse(evidence.expiresAt), now = Date.now();
      if (evidence.tenantId !== plan.tenantId || evidence.target !== plan.target
        || evidence.deploymentUid !== plan.expectedDeploymentUid || evidence.deploymentSpecSha256 !== plan.expectedSpecSha256
        || evidence.image !== image || issued > now + 30_000 || expires <= now || expires <= issued || expires - issued > 3_600_000) {
        return fail('Preflight evidence binding or freshness mismatch');
      }
    }
    patch(previous, proposed, 1, true);
    if (!plan.execute) return { status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
      correlationId, runbookId, namespace, deployment, container: containerName, image,
      mode: 'DRY_RUN', replicas: 1, liveReadinessAttested: false,
    }) };
    attempted = true;
    patch(previous, proposed, 1);
    run(['rollout', 'status', `deployment/${deployment}`, '--timeout=600s'], 660_000);
    const current = read();
    if (current.metadata.uid !== previous.metadata.uid || current.spec.replicas !== 1
      || !isDeepStrictEqual(current.spec.template, proposed) || !current.status
      || (current.status.observedGeneration ?? 0) < current.metadata.generation
      || current.status.replicas !== 1 || current.status.updatedReplicas !== 1
      || current.status.readyReplicas !== 1 || current.status.availableReplicas !== 1) throw new Error('Deployment health gate failed');
    const selector = Object.entries(previous.spec.selector.matchLabels).map(([key, value]) => `${key}=${value}`).join(',');
    const replicaSets = JSON.parse(run(['get', 'replicasets', '-l', selector, '-o', 'json'])) as {
      items?: Array<{ metadata: { uid: string; ownerReferences?: Array<{ uid: string; kind: string; controller?: boolean }> } }> };
    const owned = new Set((replicaSets.items ?? []).filter(value => value.metadata.ownerReferences?.some(owner =>
      owner.kind === 'Deployment' && owner.controller === true && owner.uid === current.metadata.uid)).map(value => value.metadata.uid));
    const pods = JSON.parse(run(['get', 'pods', '-l', selector, '-o', 'json'])) as {
      items?: Array<{
        metadata: { deletionTimestamp?: string; ownerReferences?: Array<{ uid: string; kind: string; controller?: boolean }> };
        status?: { conditions?: Array<{ type: string; status: string }>;
          containerStatuses?: Array<{ name: string; ready: boolean; imageID: string }> };
      }>;
    };
    const verifiedPods = (pods.items ?? []).filter(pod => !pod.metadata.deletionTimestamp
      && pod.metadata.ownerReferences?.some(owner => owner.kind === 'ReplicaSet' && owner.controller === true && owned.has(owner.uid))
      && pod.status?.conditions?.some(value => value.type === 'Ready' && value.status === 'True')
      && pod.status.containerStatuses?.some(value => value.name === containerName && value.ready
        && value.imageID.replace(/^docker-pullable:\/\//, '') === image));
    if (verifiedPods.length !== 1) throw new Error('Owned Ready pod digest gate failed');
    return { status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
      correlationId, runbookId, namespace, deployment, image, replicas: 1, ownedReadyPodDigestVerified: true,
    }) };
  } catch (error: unknown) {
    const reason = error instanceof z.ZodError || error instanceof SyntaxError
      ? 'Invalid deployment/preflight evidence shape' : error instanceof Error ? error.message : 'Activation failed';
    if (!attempted || !previous || !proposed) return fail(reason);
    try {
      const current = read();
      if (current.metadata.uid !== previous.metadata.uid) return fail(`${reason}; rollback refused: deployment replaced`);
      if (current.spec.replicas === 0 && isDeepStrictEqual(current.spec.template, previous.spec.template)) {
        return fail(`${reason}; original stopped state retained`);
      }
      if (current.spec.replicas !== 1 || !isDeepStrictEqual(current.spec.template, proposed)) {
        return fail(`${reason}; rollback refused: concurrent workload change`);
      }
      patch(current, previous.spec.template, 0);
      const restored = read();
      if (restored.metadata.uid !== previous.metadata.uid || restored.spec.replicas !== 0
        || !isDeepStrictEqual(restored.spec.template, previous.spec.template)) return fail(`${reason}; stopped-state rollback not verified`);
      return fail(`${reason}; original image and zero-replica spec restored; pod termination not attested`);
    } catch {
      return fail(`${reason}; rollback outcome unresolved; operator review required`);
    }
  }
}