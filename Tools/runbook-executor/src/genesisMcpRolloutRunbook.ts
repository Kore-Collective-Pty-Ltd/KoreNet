import { z } from 'zod';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { genesisEdgeFetch, isRoutableGenesisPodIp, verifyGenesisProtocol, verifyGenesisReadiness, type GenesisPodEndpoint } from './genesisMcpRolloutProbe';
import { verifyGenesisBuildEvidence, type GenesisBuildEvidence } from './genesisMcpBuildEvidence';

export const MCP_GENESIS_ROLLOUT_RUNBOOK_ID = 'RB-MCP-GENESIS-ROLLOUT-001';
export const GENESIS_TARGET = Object.freeze({
  context: 'akskoreneet',
  namespace: 'korenet-copilot',
  deployment: 'mcp-genesis',
  container: 'mcp-genesis',
  endpoint: 'https://mcp-genesis.korenet.cloud',
});

const hash = z.string().regex(/^[a-f0-9]{64}$/);
const image = z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/genesis@sha256:[a-f0-9]{64}$/);
const parametersSchema = z.object({
  image,
  rollbackImage: image,
  sourceCommit: z.string().regex(/^[a-f0-9]{40}$/),
  expectedSnapshotSha256: hash,
  buildEvidenceSha256: hash,
  rollbackEvidenceSha256: hash,
  correlationId: z.string().uuid(),
  rollbackOnFailure: z.literal(true),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    requestedAction: z.literal('ROLLOUT_MCP_GENESIS'),
    movesMoney: z.literal(false),
    genesisActivation: z.literal(false),
  }).strict(),
}).strict().refine(value => value.image !== value.rollbackImage);

export type GenesisRolloutParameters = z.infer<typeof parametersSchema>;

export function parseGenesisRolloutParameters(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): GenesisRolloutParameters {
  const parsed = parametersSchema.safeParse(parameters);
  if (runbookId !== MCP_GENESIS_ROLLOUT_RUNBOOK_ID || !parsed.success
    || parsed.data.correlationId !== correlationId) {
    throw new Error('Invalid Genesis rollout parameters or correlation binding');
  }
  return parsed.data;
}

const metadataSchema = z.object({
  name: z.string(), uid: z.string().min(1), resourceVersion: z.string().min(1),
  generation: z.number().optional(), deletionTimestamp: z.string().optional(),
  ownerReferences: z.array(z.object({ uid: z.string(), kind: z.string(), controller: z.boolean().optional() })).optional(),
}).passthrough();
const deploymentSchema = z.object({
  metadata: metadataSchema,
  spec: z.object({
    replicas: z.number().int().positive(),
    template: z.object({ spec: z.object({ containers: z.array(z.object({ name: z.string(), image: z.string() }).passthrough()) }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({ observedGeneration: z.number(), updatedReplicas: z.number(), readyReplicas: z.number(), availableReplicas: z.number(), replicas: z.number() }).passthrough().optional(),
}).passthrough();
const podSchema = z.object({
  metadata: metadataSchema,
  status: z.object({
    phase: z.string().optional(),
    podIP: z.string().optional(),
    conditions: z.array(z.object({ type: z.string(), status: z.string() }).passthrough()).optional(),
    containerStatuses: z.array(z.object({ name: z.string(), ready: z.boolean(), imageID: z.string() }).passthrough()).optional(),
  }).passthrough(),
}).passthrough();
export type GenesisDeployment = z.infer<typeof deploymentSchema>;
type GenesisPod = z.infer<typeof podSchema>;
export type GenesisSnapshot = { observedAt: string; deployment: GenesisDeployment; pods: GenesisPod[] };
export type GenesisCommand = (program: string, args: string[]) => string;
export type GenesisRolloutPorts = {
  command: GenesisCommand;
  verifyBuild: (build: GenesisBuildEvidence) => Promise<void>;
  evidence: (digest: string) => Buffer;
  readiness: () => Promise<void>;
  protocol: (correlationId: string, pods: GenesisPodEndpoint[]) => Promise<void>;
  now: () => number;
};
export type GenesisRolloutResult = {
  status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string;
  rollback?: 'VERIFIED' | 'FAILED' | 'NOT_ATTEMPTED';
};

export function genesisEvidenceHash(value: unknown): string {
  const canonical = (item: unknown): unknown => {
    if (Array.isArray(item)) return item.map(canonical);
    if (item && typeof item === 'object') return Object.fromEntries(Object.entries(item)
      .sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
      .map(([key, child]) => [key, canonical(child)]));
    return item;
  };
  return createHash('sha256').update(JSON.stringify(canonical(value))).digest('hex');
}

function run(program: string, args: string[]): string {
  const result = spawnSync(program, args, { encoding: 'utf8', timeout: args.includes('rollout') ? 660_000 : 120_000, maxBuffer: 8 * 1024 * 1024 });
  if (result.status !== 0) throw new Error(`${program} ${args.includes('rollout') ? 'rollout' : 'command'} failed`);
  return result.stdout;
}

function defaults(): GenesisRolloutPorts {
  let http: ReturnType<typeof genesisEdgeFetch> | undefined;
  const edge = () => http ??= genesisEdgeFetch();
  return {
    command: run,
    verifyBuild: verifyGenesisBuildEvidence,
    evidence: digest => {
      const directory = process.env['GENESIS_ROLLOUT_EVIDENCE_DIR'];
      if (!directory || !/^[a-f0-9]{64}$/.test(digest)) throw new Error('Genesis evidence directory is required');
      const buffer = readFileSync(join(directory, `${digest}.json`));
      if (buffer.length > 4 * 1024 * 1024) throw new Error('Genesis evidence exceeds limit');
      return buffer;
    },
    readiness: () => verifyGenesisReadiness(edge()),
    protocol: async (correlationId, pods) => {
      await verifyGenesisProtocol(edge(), correlationId);
      const { verifyGenesisOwnedPods } = await import('./genesisMcpRolloutProbe');
      await verifyGenesisOwnedPods(pods, correlationId);
    },
    now: Date.now,
  };
}

function kubectl(ports: GenesisRolloutPorts, args: string[]): string {
  return ports.command('kubectl', ['--context', GENESIS_TARGET.context, '-n', GENESIS_TARGET.namespace, ...args]);
}

function readDeployment(ports: GenesisRolloutPorts): GenesisDeployment {
  const deployment = deploymentSchema.parse(JSON.parse(kubectl(ports, ['get', 'deployment', GENESIS_TARGET.deployment, '-o', 'json'])));
  if (deployment.metadata.name !== GENESIS_TARGET.deployment || deployment.metadata.deletionTimestamp) throw new Error('Genesis deployment identity mismatch');
  return deployment;
}

function ownedPods(ports: GenesisRolloutPorts, deployment: GenesisDeployment, expectedImage: string): GenesisPod[] {
  const replicas = z.object({ items: z.array(z.object({ metadata: metadataSchema })) }).parse(JSON.parse(kubectl(ports, ['get', 'replicasets', '-o', 'json'])));
  const replicaIds = new Set(replicas.items.filter(replica => replica.metadata.ownerReferences?.some(owner =>
    owner.kind === 'Deployment' && owner.uid === deployment.metadata.uid && owner.controller === true)).map(replica => replica.metadata.uid));
  const allPods = z.object({ items: z.array(z.object({ metadata: metadataSchema }).passthrough()) }).parse(JSON.parse(kubectl(ports, ['get', 'pods', '-o', 'json'])));
  const pods = allPods.items.filter(pod => !pod.metadata.deletionTimestamp && pod.metadata.ownerReferences?.some(owner =>
    owner.kind === 'ReplicaSet' && owner.controller === true && replicaIds.has(owner.uid))).map(pod => podSchema.parse(pod));
  const desired = deployment.spec.replicas;
  const status = deployment.status;
  if (pods.length !== desired || !status || status.observedGeneration !== deployment.metadata.generation
    || [status.replicas, status.readyReplicas, status.updatedReplicas, status.availableReplicas].some(count => count !== desired)
    || pods.some(pod => pod.status.phase !== 'Running' || !isRoutableGenesisPodIp(pod.status.podIP ?? '')
      || !pod.status.conditions?.some(condition => condition.type === 'Ready' && condition.status === 'True')
      || !pod.status.containerStatuses?.some(container => container.name === GENESIS_TARGET.container && container.ready
        && container.imageID.replace(/^docker-pullable:\/\//, '') === expectedImage))) {
    throw new Error('All owned Genesis replicas must be Running with a routable address and attest the exact image and readiness');
  }
  return pods.sort((left, right) => left.metadata.name.localeCompare(right.metadata.name));
}

function endpoints(pods: GenesisPod[]): GenesisPodEndpoint[] {
  return pods.map(pod => ({ name: pod.metadata.name, ip: pod.status.podIP! }));
}

function evidence(ports: GenesisRolloutPorts, digest: string): unknown {
  const raw = ports.evidence(digest);
  if (createHash('sha256').update(raw).digest('hex') !== digest) throw new Error('Genesis evidence hash mismatch');
  return JSON.parse(raw.toString('utf8'));
}

const buildSchema = z.object({
  image, sourceCommit: z.string().regex(/^[a-f0-9]{40}$/),
  sourceTree: z.string().regex(/^[a-f0-9]{40}$/),
  runtimeSha256: hash,
  workflowRunId: z.string().regex(/^[0-9]+$/),
}).strict();

async function verifyBuild(ports: GenesisRolloutPorts, input: GenesisRolloutParameters): Promise<void> {
  const build = buildSchema.parse(evidence(ports, input.buildEvidenceSha256));
  if (build.image !== input.image || build.sourceCommit !== input.sourceCommit) throw new Error('Genesis build evidence binding mismatch');
  await ports.verifyBuild(build);
}

function imageIndex(deployment: GenesisDeployment): number {
  const matches = deployment.spec.template.spec.containers.map((container, index) => ({ container, index }))
    .filter(item => item.container.name === GENESIS_TARGET.container);
  if (matches.length !== 1) throw new Error('Genesis container identity mismatch');
  return matches[0]!.index;
}

function patchImage(ports: GenesisRolloutPorts, current: GenesisDeployment, desired: string, dryRun = false): void {
  const patch = [
    { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
    { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
    { op: 'test', path: '/spec', value: current.spec },
    { op: 'replace', path: `/spec/template/spec/containers/${imageIndex(current)}/image`, value: desired },
  ];
  kubectl(ports, ['patch', 'deployment', GENESIS_TARGET.deployment, '--type=json', '--patch', JSON.stringify(patch),
    ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
}

export async function dispatchGenesisMcpRolloutRunbook(
  correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports: GenesisRolloutPorts = defaults(),
): Promise<GenesisRolloutResult> {
  let baseline: GenesisDeployment | undefined;
  let candidate: GenesisDeployment['spec'] | undefined;
  let mutated = false;
  let input: GenesisRolloutParameters | undefined;
  try {
    input = parseGenesisRolloutParameters(correlationId, runbookId, parameters);
    await verifyBuild(ports, input);
    baseline = readDeployment(ports);
    const pods = ownedPods(ports, baseline, input.rollbackImage);
    const rollback = z.object({ observedAt: z.string().datetime({ offset: true }), deployment: deploymentSchema, pods: z.array(podSchema) }).strict()
      .parse(evidence(ports, input.rollbackEvidenceSha256));
    const age = ports.now() - Date.parse(rollback.observedAt);
    if (age < 0 || age > 300_000 || genesisEvidenceHash(rollback) !== input.expectedSnapshotSha256
      || genesisEvidenceHash({ uid: rollback.deployment.metadata.uid, spec: rollback.deployment.spec }) !== genesisEvidenceHash({ uid: baseline.metadata.uid, spec: baseline.spec })
      || genesisEvidenceHash(rollback.pods.map(pod => ({ uid: pod.metadata.uid, status: pod.status }))) !== genesisEvidenceHash(pods.map(pod => ({ uid: pod.metadata.uid, status: pod.status })))) {
      throw new Error('Genesis approval snapshot is stale or drifted');
    }
    if (baseline.spec.template.spec.containers[imageIndex(baseline)]!.image !== input.rollbackImage) throw new Error('Genesis baseline image mismatch');
    await ports.readiness();
    patchImage(ports, baseline, input.image, true);
    if (!input.execute) return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, mode: 'DRY_RUN', target: GENESIS_TARGET }), stderrTail: '' };
    const current = readDeployment(ports);
    if (current.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(current.spec) !== genesisEvidenceHash(baseline.spec)) throw new Error('Concurrent Genesis baseline change');
    candidate = structuredClone(baseline.spec);
    candidate.template.spec.containers[imageIndex(baseline)]!.image = input.image;
    mutated = true;
    patchImage(ports, current, input.image);
    kubectl(ports, ['rollout', 'status', `deployment/${GENESIS_TARGET.deployment}`, '--timeout=600s']);
    const observed = readDeployment(ports);
    if (observed.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(observed.spec) !== genesisEvidenceHash(candidate)) throw new Error('Non-image Genesis spec drift');
    const readyPods = ownedPods(ports, observed, input.image);
    await ports.readiness();
    await ports.protocol(correlationId, endpoints(readyPods));
    const finalState = readDeployment(ports);
    if (finalState.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(finalState.spec) !== genesisEvidenceHash(candidate)) throw new Error('Genesis changed during protocol verification');
    ownedPods(ports, finalState, input.image);
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, mode: 'APPLIED', image: input.image, replicas: readyPods.length, protocol: 'VERIFIED' }), stderrTail: '' };
  } catch (error: unknown) {
    let rollback: 'VERIFIED' | 'FAILED' | 'NOT_ATTEMPTED' = 'NOT_ATTEMPTED';
    if (mutated && baseline && candidate && input) {
      rollback = 'FAILED';
      try {
        const current = readDeployment(ports);
        if (current.metadata.uid !== baseline.metadata.uid) throw new Error('Genesis deployment replaced during rollback');
        const currentHash = genesisEvidenceHash(current.spec);
        if (currentHash === genesisEvidenceHash(candidate)) patchImage(ports, current, input.rollbackImage);
        else if (currentHash !== genesisEvidenceHash(baseline.spec)) throw new Error('Concurrent change prevents Genesis rollback');
        kubectl(ports, ['rollout', 'status', `deployment/${GENESIS_TARGET.deployment}`, '--timeout=600s']);
        const restored = readDeployment(ports);
        if (restored.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(restored.spec) !== genesisEvidenceHash(baseline.spec)) throw new Error('Genesis rollback spec mismatch');
        ownedPods(ports, restored, input.rollbackImage);
        await ports.readiness();
        rollback = 'VERIFIED';
      } catch { rollback = 'FAILED'; }
    }
    return { status: 'FAILED', exitCode: 1, rollback,
      stdoutTail: JSON.stringify({ correlationId, rollback, severity: rollback === 'FAILED' ? 'CRITICAL' : 'HIGH' }),
      stderrTail: error instanceof Error ? error.message : 'Genesis rollout failed' };
  }
}
