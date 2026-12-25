import { mkdir, open, readFile } from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { isAbsolute, join } from 'node:path';
import { createHash } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

export const CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID = 'RB-CARD-MANAGER-GRAPH-REPAIR-001';
const namespace = 'korenet';
const target = 'korenet-akskoreneet-korevirtualcardmanager';
const containerName = 'korevirtualcardmanager';
const graphNames = ['MicrosoftGraph__TenantId', 'MicrosoftGraph__ClientId', 'MicrosoftGraph__ClientSecret'];
const parametersSchema = z.object({
  execute: z.boolean().default(false),
  expectedArgoRevision: z.string().regex(/^[a-f0-9]{40}$/),
  expectedImage: z.string().regex(/^korenetsacr\.azurecr\.io\/korenet-api(?::[A-Za-z0-9_.-]+|@sha256:[a-f0-9]{64})$/),
  sourceRevision: z.literal('8fdd8cc19b927d33da58f7b83d74df19368b2e1f'),
  executionIntentObject: z.object({
    runbookId: z.literal(CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID),
    requestedAction: z.literal('REPAIR_CARD_MANAGER_GRAPH_REFERENCES'),
    movesMoney: z.literal(false),
  }).strict(),
}).strict();
const environmentSchema = z.object({ name: z.string(), value: z.string().optional(), valueFrom: z.unknown().optional() }).passthrough();
const workloadSchema = z.object({
  metadata: z.object({ name: z.literal(target), namespace: z.literal(namespace), uid: z.string().min(1), resourceVersion: z.string().min(1), generation: z.number().int().positive() }),
  spec: z.object({ replicas: z.number().int().positive(), template: z.object({
    spec: z.object({ containers: z.array(z.object({ name: z.string(), image: z.string(), env: z.array(environmentSchema) }).passthrough()) }).passthrough(),
  }).passthrough() }).passthrough(),
  status: z.object({ observedGeneration: z.number().optional(), replicas: z.number().optional(), updatedReplicas: z.number().optional(), readyReplicas: z.number().optional(), availableReplicas: z.number().optional() }).optional(),
});
type Workload = z.infer<typeof workloadSchema>;
type Template = Workload['spec']['template'];
export type CardManagerRepairDependencies = {
  run: (args: string[], input?: string) => Promise<string>;
  persist: (correlationId: string, evidence: Record<string, unknown>) => Promise<void>;
};
export async function cardManagerConnectionArgs(
  environment: NodeJS.ProcessEnv = process.env,
  readNamespace: () => Promise<string> = () => readFile('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8'),
): Promise<string[]> {
  if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT'])
    return ['--context', 'akskoreneet'];
  if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] ||
      (await readNamespace()).trim() !== 'korenet-copilot') throw new Error('Invalid executor pod environment');
  return ['--kubeconfig=/dev/null'];
}

export async function runCardManagerKubectl(args: string[], input?: string): Promise<string> {
  const connection = await cardManagerConnectionArgs();
  return new Promise((resolve, reject) => {
    const child = spawn('kubectl', [...connection, ...args], { stdio: ['pipe', 'pipe', 'pipe'] });
    const chunks: Buffer[] = [];
    let bytes = 0;
    let settled = false;
    const finish = (failed: boolean) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (failed) reject(new Error('Kubernetes operation failed'));
      else resolve(Buffer.concat(chunks).toString('utf8'));
    };
    const timer = setTimeout(() => { child.kill('SIGKILL'); finish(true); }, 660_000);
    child.stdout.on('data', (chunk: Buffer) => {
      bytes += chunk.length;
      if (bytes > 8 * 1024 * 1024) { child.kill('SIGKILL'); finish(true); }
      else chunks.push(chunk);
    });
    child.stderr.resume();
    child.on('error', () => finish(true));
    child.stdin.on('error', () => { child.kill('SIGKILL'); finish(true); });
    child.on('close', code => finish(code !== 0));
    child.stdin.end(input);
  });
}

const defaults: CardManagerRepairDependencies = {
  run: runCardManagerKubectl,
  persist: async (correlationId, evidence) => {
    const root = process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'];
    if (!root || !isAbsolute(root)) throw new Error('Durable evidence directory required');
    const directory = join(root, CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID);
    await mkdir(directory, { recursive: true, mode: 0o700 });
    const file = await open(join(directory, `${correlationId}.json`), 'wx', 0o600);
    try { await file.writeFile(JSON.stringify(evidence)); await file.sync(); } finally { await file.close(); }
  },
};

export async function dispatchCardManagerGraphRepairRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, dependencies: CardManagerRepairDependencies = defaults,
): Promise<{ status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string }> {
  let stage = 'validation';
  const evidence = { eventType: 'card_manager.graph_reference_repair', correlationId, causationId: correlationId,
    timestampUtc: new Date().toISOString(), runbookId, namespace, deployment: target, movesMoney: false };
  const outcome = (success: boolean, detail: string) => ({
    status: success ? 'COMPLETED' as const : 'FAILED' as const, exitCode: success ? 0 : 1,
    stdoutTail: JSON.stringify({ ...evidence, stage, detail, graphAuthenticationVerified: false, gitOpsConvergenceVerified: false }),
    stderrTail: success ? '' : `Card-manager repair failed at ${stage}: ${detail}`,
  });
  const parsed = parametersSchema.safeParse(parameters);
  if (!parsed.success || runbookId !== CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success)
    return outcome(false, 'Invalid request');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return outcome(false, 'Confirmation mismatch');
  const plan = parsed.data;
  const read = async () => workloadSchema.parse(JSON.parse(await dependencies.run(['-n', namespace, 'get', 'deployment', target, '-o', 'json'])));
  let argoSpec: unknown;
  let argoUid: string | undefined;
  const checkArgo = async () => {
    const app = z.object({
      metadata: z.object({ uid: z.string().min(1) }),
      spec: z.object({ source: z.object({ targetRevision: z.literal(plan.expectedArgoRevision),
        repoURL: z.literal('https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'), path: z.literal('Infrastructure/helm/korenet-umbrella') }).passthrough(),
        destination: z.object({ namespace: z.literal(namespace), server: z.literal('https://kubernetes.default.svc') }).passthrough() }).passthrough(),
      operation: z.unknown().optional(), status: z.object({ operationState: z.object({ phase: z.string() }).passthrough().optional() }).passthrough().optional(),
    }).parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', 'application', 'korenet-akskoreneet', '-o', 'json'])));
    if (app.operation || ['Running', 'Terminating'].includes(app.status?.operationState?.phase ?? '')) throw new Error('Argo active');
    if (argoUid && (app.metadata.uid !== argoUid || !isDeepStrictEqual(app.spec, argoSpec))) throw new Error('Argo changed');
    argoUid = app.metadata.uid;
    argoSpec = app.spec;
  };
  const healthy = (workload: Workload) => !!workload.status &&
    (workload.status.observedGeneration ?? -1) >= workload.metadata.generation &&
    [workload.status.replicas, workload.status.updatedReplicas, workload.status.readyReplicas, workload.status.availableReplicas]
      .every(count => count === workload.spec.replicas);
  let previous: Workload | undefined;
  let proposed: Template | undefined;
  let index = -1;
  let attempted = false;
  const patch = async (current: Workload, template: Template, dryRun = false) => {
    const operations = [
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: '/spec/replicas', value: current.spec.replicas },
      { op: 'test', path: '/spec/template', value: current.spec.template },
      { op: 'replace', path: `/spec/template/spec/containers/${index}/env`, value: template.spec.containers[index]!.env },
    ];
    await dependencies.run(['-n', namespace, 'patch', 'deployment', target, '--type=json', '--patch-file=/dev/stdin',
      ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name'], JSON.stringify(operations));
  };
  try {
    stage = 'argo-preflight';
    await checkArgo();
    stage = 'deployment-preflight';
    previous = await read();
    const containers = previous.spec.template.spec.containers;
    if (containers.filter(container => container.name === containerName).length !== 1) throw new Error('Target container missing');
    index = containers.findIndex(container => container.name === containerName);
    const container = containers[index]!;
    if (container.image !== plan.expectedImage || new Set(container.env.map(entry => entry.name)).size !== container.env.length)
      throw new Error('Image or environment mismatch');
    const priorGraph = container.env.filter(entry => graphNames.includes(entry.name));
    if (priorGraph.some(entry => entry.value !== undefined || !entry.valueFrom)) throw new Error('Only reference baselines supported');
    proposed = JSON.parse(JSON.stringify(previous.spec.template)) as Template;
    proposed.spec.containers[index]!.env = [...container.env.filter(entry => !graphNames.includes(entry.name)),
      ...graphNames.map(name => ({ name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: name, optional: false } } }))];
    if (isDeepStrictEqual(previous.spec.template, proposed)) return outcome(healthy(previous), healthy(previous) ? 'Already repaired and ready' : 'References applied but not ready');
    stage = 'server-dry-run';
    await patch(previous, proposed, true);
    if (!plan.execute) return outcome(true, 'DRY_RUN: three Graph references only; credential validity not checked');
    stage = 'persist';
    await dependencies.persist(correlationId, { ...evidence, sourceRevision: plan.sourceRevision,
      expectedArgoRevision: plan.expectedArgoRevision, uid: previous.metadata.uid, resourceVersion: previous.metadata.resourceVersion,
      previousGraphReferences: priorGraph, image: container.image,
      templateSha256: createHash('sha256').update(JSON.stringify(previous.spec.template)).digest('hex') });
    stage = 'pre-apply-drift';
    await checkArgo();
    const current = await read();
    if (current.metadata.uid !== previous.metadata.uid || current.spec.replicas !== previous.spec.replicas ||
        !isDeepStrictEqual(current.spec.template, previous.spec.template)) throw new Error('Deployment changed');
    stage = 'apply';
    attempted = true;
    await patch(current, proposed);
    stage = 'rollout';
    await dependencies.run(['-n', namespace, 'rollout', 'status', `deployment/${target}`, '--timeout=600s']);
    stage = 'verification';
    await checkArgo();
    const verified = await read();
    if (verified.metadata.uid !== previous.metadata.uid || verified.spec.replicas !== previous.spec.replicas ||
        !isDeepStrictEqual(verified.spec.template, proposed) || !healthy(verified)) throw new Error('Readiness or reference mismatch');
    return outcome(true, 'APPLIED: exact references and updated available replicas verified; immutable GitOps release still required');
  } catch {
    if (!attempted || !previous || !proposed) return outcome(false, 'No mutation attempted');
    try {
      const current = await read();
      if (current.metadata.uid !== previous.metadata.uid || current.spec.replicas !== previous.spec.replicas)
        return outcome(false, 'Rollback refused: identity or replica drift');
      if (isDeepStrictEqual(current.spec.template, previous.spec.template)) return outcome(false, 'Original template retained');
      if (!isDeepStrictEqual(current.spec.template, proposed)) return outcome(false, 'Rollback refused: concurrent template change');
      await patch(current, previous.spec.template);
      const restored = await read();
      if (restored.metadata.uid !== previous.metadata.uid || !isDeepStrictEqual(restored.spec.template, previous.spec.template))
        return outcome(false, 'Rollback verification failed');
      return outcome(false, 'Original references restored; baseline health remains unverified');
    } catch { return outcome(false, 'Rollback failed; operator intervention required'); }
  }
}
