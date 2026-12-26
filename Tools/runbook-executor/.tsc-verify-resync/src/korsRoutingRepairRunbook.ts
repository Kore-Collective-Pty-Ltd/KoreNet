import { spawn } from 'node:child_process';
import { mkdir, open } from 'node:fs/promises';
import { isAbsolute, join } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { repairKubectlConnectionArgs } from './korsPrerequisiteRepairRunbook';

export const KORS_ROUTING_REPAIR_RUNBOOK_ID = 'RB-KORS-PASA-RTGS-ROUTES-001';
const target = 'kors-golive';
const namespace = 'korenet';
const application = 'korenet-akskoreneet';
export const KORS_ROUTING_SOURCE_REVISION = '2dd1d8578fe153cea564703778feead3a3fab1fa';
export const korsRouteChanges = [
  ['MessagingRails__PASA__GatewayUrl', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/PASA', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/PASA'],
  ['MessagingRails__RTGS__GatewayUrl', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/RTGS', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/RTGS'],
  ['PASA_GATEWAY_URL', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/PASA', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/PASA'],
  ['RTGS_GATEWAY_URL', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/RTGS', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/RTGS'],
  ['MessagingRails__PASA__UpstreamGatewayUrl', 'http://rtgs-connector:8080', 'http://rtgs-connector.default.svc.cluster.local:8080'],
  ['MessagingRails__RTGS__UpstreamGatewayUrl', 'http://rtgs-connector:8080', 'http://rtgs-connector.default.svc.cluster.local:8080'],
  ['MessagingRails__InstitutionalRouting__RtgsConnectorBaseUrl', 'http://rtgs-connector:8080', 'http://rtgs-connector.default.svc.cluster.local:8080'],
] as const;
const paramsSchema = z.object({
  execute: z.boolean().default(false),
  expectedArgoRevision: z.string().regex(/^[a-f0-9]{40}$/),
  sourceRevision: z.literal(KORS_ROUTING_SOURCE_REVISION),
  executionIntentObject: z.object({
    runbookId: z.literal(KORS_ROUTING_REPAIR_RUNBOOK_ID), requestedAction: z.literal('REPAIR_KORS_PASA_RTGS_URLS'),
    movesMoney: z.literal(false), financialExecution: z.literal(false), verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const metadataSchema = z.object({
  name: z.string(), namespace: z.string(), uid: z.string().uuid(), resourceVersion: z.string().min(1),
  generation: z.number().int().positive().optional(),
}).passthrough();
const deploymentSchema = z.object({
  metadata: metadataSchema,
  spec: z.object({ replicas: z.number().int().positive(), template: z.object({
    metadata: z.object({ labels: z.record(z.string()) }).passthrough(),
    spec: z.object({ containers: z.array(z.object({
      name: z.string(), image: z.string(), env: z.array(z.object({ name: z.string(), value: z.string().optional(), valueFrom: z.unknown().optional() }).passthrough()),
    }).passthrough()) }).passthrough(),
  }).passthrough() }).passthrough(),
  status: z.object({ observedGeneration: z.number().optional(), replicas: z.number().optional(), updatedReplicas: z.number().optional(),
    readyReplicas: z.number().optional(), availableReplicas: z.number().optional() }).optional(),
});
type Deployment = z.infer<typeof deploymentSchema>;
export type RoutingRepairDependencies = {
  run: (args: string[], input?: string) => string | Promise<string>;
  persist: (correlationId: string, evidence: Record<string, unknown>) => void | Promise<void>;
};
export type RoutingRepairResult = { status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string };
export const runRoutingKubectl = (args: string[], input?: string): Promise<string> => new Promise((resolve, reject) => {
  const child = spawn('kubectl', [...repairKubectlConnectionArgs(), '--request-timeout=30s', ...args], {
    stdio: ['pipe', 'pipe', 'pipe'],
  });
  const chunks: Buffer[] = [];
  let bytes = 0;
  let failed = false;
  const timer = setTimeout(() => { failed = true; child.kill('SIGKILL'); }, 660_000);
  child.stdout.on('data', (chunk: Buffer) => {
    bytes += chunk.length;
    if (bytes > 4 * 1024 * 1024) { failed = true; child.kill('SIGKILL'); }
    else chunks.push(chunk);
  });
  child.stderr.resume();
  child.on('error', () => { failed = true; });
  child.stdin.on('error', () => { failed = true; child.kill('SIGKILL'); });
  child.on('close', code => {
    clearTimeout(timer);
    if (failed || code !== 0) reject(new Error('Kubernetes operation failed'));
    else resolve(Buffer.concat(chunks).toString('utf8'));
  });
  child.stdin.end(input);
});
const defaults: RoutingRepairDependencies = {
  run: runRoutingKubectl,
  persist: async (correlationId, evidence) => {
    const root = process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'];
    if (!root || !isAbsolute(root)) throw new Error('Durable evidence directory required');
    const directory = join(root, KORS_ROUTING_REPAIR_RUNBOOK_ID);
    await mkdir(directory, { recursive: true, mode: 0o700 });
    const descriptor = await open(join(directory, `${correlationId}.json`), 'wx', 0o600);
    try { await descriptor.writeFile(JSON.stringify(evidence)); await descriptor.sync(); }
    finally { await descriptor.close(); }
  },
};

export async function dispatchKorsRoutingRepairRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, dependencies: RoutingRepairDependencies = defaults,
): Promise<RoutingRepairResult> {
  const parsed = paramsSchema.safeParse(parameters);
  let stage = 'validation';
  const evidence = { correlationId, causationId: correlationId, runbookId, timestampUtc: new Date().toISOString(),
    eventType: 'kors.routes.repair', namespace, deployment: target, sourceRevision: KORS_ROUTING_SOURCE_REVISION };
  const failed = (rollback: string): RoutingRepairResult => ({ status: 'FAILED', exitCode: 1,
    stdoutTail: JSON.stringify({ ...evidence, stage, rollback }), stderrTail: `Routing repair failed at ${stage}; rollback=${rollback}. No raw subprocess output exposed.` });
  if (!parsed.success || runbookId !== KORS_ROUTING_REPAIR_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success) return failed('not-needed');
  const plan = parsed.data;
  if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return failed('confirmation-required');
  const read = async (kind: string, name: string, ns = namespace): Promise<unknown> => JSON.parse(await dependencies.run(['-n', ns, 'get', kind, name, '-o', 'json']));
  const readDeployment = async (): Promise<Deployment> => {
    const document = deploymentSchema.parse(await read('deployment', target));
    if (document.metadata.name !== target || document.metadata.namespace !== namespace || !document.metadata.generation) throw new Error('Unexpected deployment');
    return document;
  };
  const ready = (document: Deployment): boolean => !!document.status &&
    (document.status.observedGeneration ?? 0) >= document.metadata.generation! &&
    [document.status.replicas, document.status.updatedReplicas, document.status.readyReplicas, document.status.availableReplicas]
      .every(count => count === document.spec.replicas);
  const readArgo = async () => z.object({
    metadata: metadataSchema,
    spec: z.object({ source: z.object({ repoURL: z.literal('https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'),
      path: z.literal('Infrastructure/helm/korenet-umbrella'), targetRevision: z.literal(plan.expectedArgoRevision) }).passthrough(),
    destination: z.object({ server: z.literal('https://kubernetes.default.svc'), namespace: z.literal(namespace) }).passthrough() }).passthrough(),
    operation: z.unknown().optional(), status: z.object({ operationState: z.object({ phase: z.string() }).optional() }).passthrough().optional(),
  }).parse(await read('application', application, 'argocd'));
  let argoBaseline: Awaited<ReturnType<typeof readArgo>> | undefined;
  const checkArgo = async () => {
    const current = await readArgo();
    if (current.metadata.name !== application || current.metadata.namespace !== 'argocd' || current.operation ||
        ['Running', 'Terminating'].includes(current.status?.operationState?.phase ?? '')) throw new Error('Argo sync is active');
    if (argoBaseline && (current.metadata.uid !== argoBaseline.metadata.uid || !isDeepStrictEqual(current.spec, argoBaseline.spec))) throw new Error('Argo configuration changed');
    return current;
  };
  const checkServices = async (deployment: Deployment) => {
    for (const [ns, name] of [[namespace, target], ['default', 'rtgs-connector']]) {
      const service = z.object({ metadata: metadataSchema, spec: z.object({ type: z.literal('ClusterIP'), selector: z.record(z.string()),
        ports: z.array(z.object({ port: z.number(), protocol: z.string().optional() }).passthrough()) }).passthrough() }).parse(await read('service', name!, ns!));
      if (service.metadata.name !== name || service.metadata.namespace !== ns || !Object.keys(service.spec.selector).length ||
          !service.spec.ports.some(port => port.port === 8080 && (port.protocol ?? 'TCP') === 'TCP')) throw new Error('Service mismatch');
      if (name === target && Object.entries(service.spec.selector).some(([key, value]) => deployment.spec.template.metadata.labels[key] !== value)) throw new Error('KORS selector mismatch');
      const endpoints = z.object({ metadata: metadataSchema, subsets: z.array(z.object({
        addresses: z.array(z.object({ ip: z.string() }).passthrough()).optional(), ports: z.array(z.object({ port: z.number() }).passthrough()),
      }).passthrough()).optional() }).parse(await read('endpoints', name!, ns!));
      if (endpoints.metadata.name !== name || endpoints.metadata.namespace !== ns ||
          !endpoints.subsets?.some(subset => subset.addresses?.length && subset.ports.some(port => port.port === 8080))) throw new Error('No ready service endpoint');
    }
  };
  const patch = async (current: Deployment, template: Deployment['spec']['template'], dryRun: boolean) => {
    await dependencies.run(['-n', namespace, 'patch', 'deployment', target, '--type=json', '--patch-file=/dev/stdin', '-o', 'name',
      ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify([
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: '/spec', value: current.spec },
      { op: 'replace', path: '/spec/template', value: template },
    ]));
  };
  let baseline: Deployment | undefined;
  let desired: Deployment['spec']['template'] | undefined;
  let attempted = false;
  try {
    stage = 'argo-preflight';
    argoBaseline = await checkArgo();
    stage = 'deployment-preflight';
    baseline = await readDeployment();
    if (!ready(baseline)) throw new Error('KORS baseline unavailable');
    await checkServices(baseline);
    desired = JSON.parse(JSON.stringify(baseline.spec.template)) as Deployment['spec']['template'];
    const containers = desired.spec.containers.filter(container => container.name === target);
    if (containers.length !== 1) throw new Error('Container mismatch');
    const originals = korsRouteChanges.map(([name, before, after]) => {
      const entries = containers[0]!.env.filter(entry => entry.name === name);
      if (entries.length !== 1 || entries[0]!.valueFrom !== undefined || (entries[0]!.value !== before && entries[0]!.value !== after) ||
          Object.keys(entries[0]!).some(key => key !== 'name' && key !== 'value')) throw new Error('Unexpected route baseline');
      const original = { ...entries[0]! };
      entries[0]!.value = after;
      return original;
    });
    if (isDeepStrictEqual(desired, baseline.spec.template)) return { status: 'COMPLETED', exitCode: 0,
      stdoutTail: JSON.stringify({ ...evidence, mode: 'NO_CHANGE', transactionTestPerformed: false }), stderrTail: '' };
    stage = 'server-dry-run';
    await patch(baseline, desired, true);
    if (!plan.execute) return { status: 'COMPLETED', exitCode: 0,
      stdoutTail: JSON.stringify({ ...evidence, mode: 'DRY_RUN', routeNames: originals.map(entry => entry.name) }), stderrTail: '' };
    stage = 'persist-baseline';
    await dependencies.persist(correlationId, { ...evidence, expectedArgoRevision: plan.expectedArgoRevision,
      deploymentUid: baseline.metadata.uid, originalRoutes: originals, desiredRoutes: korsRouteChanges.map(([name, , value]) => ({ name, value })) });
    stage = 'apply';
    await checkArgo();
    const current = await readDeployment();
    if (current.metadata.uid !== baseline.metadata.uid || !isDeepStrictEqual(current.spec, baseline.spec)) throw new Error('Concurrent deployment change');
    await checkServices(current);
    attempted = true;
    await patch(current, desired, false);
    stage = 'rollout';
    await dependencies.run(['-n', namespace, 'rollout', 'status', `deployment/${target}`, '--timeout=300s']);
    stage = 'verify';
    await checkArgo();
    const deployed = await readDeployment();
    const expectedSpec = { ...baseline.spec, template: desired };
    if (deployed.metadata.uid !== baseline.metadata.uid || !isDeepStrictEqual(deployed.spec, expectedSpec) || !ready(deployed)) throw new Error('Route or replica verification failed');
    await checkServices(deployed);
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...evidence, mode: 'EXECUTE',
      routesVerified: true, replicasVerified: true, transactionTestPerformed: false,
      gitOpsPersistenceVerified: false, requiresGitOpsReconciliation: true }), stderrTail: '' };
  } catch {
    if (!attempted || !baseline || !desired) return failed('not-needed');
    try {
      const current = await readDeployment();
      if (current.metadata.uid !== baseline.metadata.uid) throw new Error('Deployment replaced');
      if (!isDeepStrictEqual(current.spec, baseline.spec)) {
        if (!isDeepStrictEqual(current.spec, { ...baseline.spec, template: desired })) throw new Error('Concurrent change');
        await patch(current, baseline.spec.template, false);
      }
      await dependencies.run(['-n', namespace, 'rollout', 'status', `deployment/${target}`, '--timeout=300s']);
      const restored = await readDeployment();
      if (restored.metadata.uid !== baseline.metadata.uid || !isDeepStrictEqual(restored.spec, baseline.spec) || !ready(restored)) throw new Error('Rollback unverified');
      return failed('baseline-restored');
    } catch { return failed('unverified-or-concurrent-change'); }
  }
}
