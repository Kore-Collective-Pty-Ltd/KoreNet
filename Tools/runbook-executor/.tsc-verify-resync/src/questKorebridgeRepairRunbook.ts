import { spawnSync } from 'node:child_process';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

export const QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID = 'RB-QUEST-KOREBRIDGE-REPIN-001';
const context = 'akskoreneet';
const namespace = 'argocd';
const appsetName = 'korenet-umbrella-multicluster';
const appName = 'korenet-akskoreneet';
const repositoryUrl = 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git';
const chartPath = 'Infrastructure/helm/korenet-umbrella';
const valuesPath = `${chartPath}/charts/quest/values.yaml`;
const newEndpoint = 'http://korebridge.korenet.svc:8008';
const revision = z.string().regex(/^[a-f0-9]{40}$/);
const parametersSchema = z.object({
  targetRevision: revision,
  rollbackRevision: revision,
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID),
    requestedAction: z.literal('REPIN_QUEST_KOREBRIDGE_PORT_ONLY'),
    movesMoney: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const documentSchema = z.object({
  metadata: z.object({ resourceVersion: z.string().min(1) }).passthrough(),
  spec: z.record(z.unknown()),
  status: z.object({
    sync: z.object({ status: z.string(), revision: z.string() }).optional(),
    health: z.object({ status: z.string() }).optional(),
    operationState: z.object({ phase: z.string() }).passthrough().optional(),
  }).passthrough().optional(),
  operation: z.unknown().optional(),
});
type Document = z.infer<typeof documentSchema>;
type RepairResult = { status: string; exitCode: number; stdoutTail: string; stderrTail: string };
const deploymentSchema = z.object({
  metadata: z.object({ generation: z.number() }),
  spec: z.object({ replicas: z.number().positive(), template: z.object({
    spec: z.object({ containers: z.array(z.object({ name: z.string(), env: z.array(z.object({
      name: z.string(), value: z.string().optional(),
    }).passthrough()) }).passthrough()) }).passthrough(),
  }).passthrough() }),
  status: z.object({ observedGeneration: z.number(), replicas: z.number(), updatedReplicas: z.number(), readyReplicas: z.number(), availableReplicas: z.number() }),
});
type Deployment = z.infer<typeof deploymentSchema>;

function verifyReady(deployment: Deployment): void {
  if (deployment.status.observedGeneration < deployment.metadata.generation ||
      ['replicas', 'updatedReplicas', 'readyReplicas', 'availableReplicas'].some(
        (key) => deployment.status[key as keyof Deployment['status']] !== deployment.spec.replicas)) {
    throw new Error('Quest replicas are not ready');
  }
}

export function verifyQuestPortOnlyDiff(before: string, after: string, changedFiles: string[]): void {
  if (!isDeepStrictEqual(changedFiles, [valuesPath])) throw new Error('Revision changes files outside the quest values file');
  const pattern = /(^[ \t]*- name: KOREBRIDGE_ENDPOINT\r?\n[ \t]*value: )http:\/\/korebridge\.korenet\.svc:80(?=\r?$)/gm;
  if ([...before.matchAll(pattern)].length !== 1 || before.replace(pattern, `$1${newEndpoint}`) !== after) {
    throw new Error('Revision must change exactly the quest KoreBridge port from 80 to 8008');
  }
}

export function dispatchQuestKorebridgeRepairRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>,
): RepairResult {
  const summary = { correlationId, runbookId, context, application: appName };
  const failed = (reason: string): RepairResult => ({ status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary), stderrTail: reason });
  const parsed = parametersSchema.safeParse(parameters);
  if (runbookId !== QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !parsed.success) {
    return failed('Invalid quest repair request');
  }
  const plan = parsed.data;
  if (plan.targetRevision === plan.rollbackRevision) return failed('Target and rollback revisions must differ');
  if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return failed('Confirmation mismatch');
  const run = (command: string, args: string[], timeout = 60_000): string => {
    const result = spawnSync(command, args, { encoding: 'utf8', timeout, maxBuffer: 4 * 1024 * 1024 });
    if (result.error || result.status !== 0) throw new Error(`${command} operation failed; no raw output returned`);
    return String(result.stdout ?? '');
  };
  const kube = (args: string[], timeout?: number): string => run('kubectl', ['--context', context, '-n', namespace, ...args], timeout);
  const read = (kind: string, name: string): Document => documentSchema.parse(JSON.parse(kube(['get', kind, name, '-o', 'json'])));
  const readDeployment = (): Deployment => deploymentSchema.parse(JSON.parse(run('kubectl', [
    '--context', context, '-n', 'korenet', 'get', 'deployment', 'korenet-akskoreneet-quest', '-o', 'json',
  ])));
  const appsetSchema = z.object({
    generators: z.array(z.object({ list: z.object({ elements: z.array(z.object({
      cluster: z.literal(context), server: z.literal('https://kubernetes.default.svc'), region: z.literal('eastus'),
    }).passthrough()).length(1) }).strict() }).strict()).length(1),
    template: z.object({ spec: z.object({ source: z.object({
      repoURL: z.literal(repositoryUrl), path: z.literal(chartPath), targetRevision: revision,
    }).passthrough() }).passthrough() }).passthrough(),
  }).passthrough();
  const patch = (current: Document, spec: Record<string, unknown>, dryRun = false): void => {
    kube(['patch', 'applicationsets.argoproj.io', appsetName, '--type=json', '--patch', JSON.stringify([
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: '/spec', value: current.spec },
      { op: 'replace', path: '/spec', value: spec },
    ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
  };
  const waitForRevision = (expected: string): void => {
    for (const condition of [
      `jsonpath={.spec.source.targetRevision}=${expected}`,
      `jsonpath={.status.sync.revision}=${expected}`,
      'jsonpath={.status.sync.status}=Synced',
      'jsonpath={.status.health.status}=Healthy',
    ]) kube(['wait', `applications.argoproj.io/${appName}`, `--for=${condition}`, '--timeout=300s'], 330_000);
    const application = read('applications.argoproj.io', appName);
    if ((application.spec.source as Record<string, unknown> | undefined)?.targetRevision !== expected ||
      application.status?.sync?.revision !== expected || application.status.sync.status !== 'Synced' ||
        application.status.health?.status !== 'Healthy' || application.operation) throw new Error('Argo reconciliation is not stable');
  };
  let previous: Document | undefined;
  let proposed: Record<string, unknown> | undefined;
  let attempted = false;
  let originalDeployment: Deployment | undefined;
  try {
    const repository = process.env.QUEST_REPAIR_SOURCE_REPOSITORY;
    if (!repository) return failed('Trusted source checkout QUEST_REPAIR_SOURCE_REPOSITORY is required');
    const git = (args: string[]): string => run('git', ['-C', repository, ...args]);
    if (git(['remote', 'get-url', 'origin']).trim() !== repositoryUrl) return failed('Unexpected source repository');
    for (const commit of [plan.rollbackRevision, plan.targetRevision]) git(['cat-file', '-e', `${commit}^{commit}`]);
    verifyQuestPortOnlyDiff(
      git(['show', `${plan.rollbackRevision}:${valuesPath}`]), git(['show', `${plan.targetRevision}:${valuesPath}`]),
      git(['diff', '--name-only', '--no-renames', plan.rollbackRevision, plan.targetRevision, '--']).trim().split(/\r?\n/),
    );
    previous = read('applicationsets.argoproj.io', appsetName);
    const spec = appsetSchema.parse(previous.spec);
    if (spec.template.spec.source.targetRevision !== plan.rollbackRevision) return failed('Rollback revision differs from live ApplicationSet pin');
    const application = read('applications.argoproj.io', appName);
    if (application.status?.sync?.status !== 'Synced' || application.status.sync.revision !== plan.rollbackRevision ||
        application.status.health?.status !== 'Healthy' || application.operation || application.status.operationState?.phase === 'Running') {
      return failed('Baseline must be Synced and Healthy with no active operation; repin could reconcile unrelated drift');
    }
    const expectedSource = JSON.parse(JSON.stringify(spec.template.spec.source)) as typeof spec.template.spec.source;
    if (expectedSource.helm) {
      const helm = z.object({ valueFiles: z.array(z.string()).optional() }).passthrough().parse(expectedSource.helm);
      if (helm.valueFiles) helm.valueFiles = helm.valueFiles.map((file) => file.replaceAll('{{region}}', 'eastus'));
      expectedSource.helm = helm;
    }
    if (!isDeepStrictEqual(application.spec.source, expectedSource)) return failed('Application source differs from its ApplicationSet template');
    originalDeployment = readDeployment();
    verifyReady(originalDeployment);
    const expectedTemplate = JSON.parse(JSON.stringify(originalDeployment.spec.template)) as Deployment['spec']['template'];
    const quest = expectedTemplate.spec.containers.filter((container) => container.name === 'quest');
    const endpoints = quest.length === 1 ? quest[0].env.filter((entry) => entry.name === 'KOREBRIDGE_ENDPOINT') : [];
    if (endpoints.length !== 1 || endpoints[0].value !== 'http://korebridge.korenet.svc:80' || 'valueFrom' in endpoints[0]) {
      return failed('Quest endpoint no longer matches the approved baseline');
    }
    endpoints[0].value = newEndpoint;
    proposed = JSON.parse(JSON.stringify(previous.spec)) as Record<string, unknown>;
    const proposedSpec = appsetSchema.parse(proposed);
    proposedSpec.template.spec.source.targetRevision = plan.targetRevision;
    proposed = proposedSpec;
    patch(previous, proposed, true);
    if (!plan.execute) return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'DRY_RUN', ...plan }), stderrTail: '' };
    attempted = true;
    patch(previous, proposed);
    waitForRevision(plan.targetRevision);
    const current = read('applicationsets.argoproj.io', appsetName);
    if (!isDeepStrictEqual(current.spec, proposed)) throw new Error('Concurrent ApplicationSet change');
    const deployed = readDeployment();
    verifyReady(deployed);
    if (!isDeepStrictEqual(deployed.spec.template, expectedTemplate) || deployed.spec.replicas !== originalDeployment.spec.replicas) {
      throw new Error('Quest template differs from the exact port-only proposal');
    }
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'EXECUTE', targetRevision: plan.targetRevision }), stderrTail: '' };
  } catch {
    if (!attempted || !previous || !proposed) return failed('Quest repin preflight failed; no live write attempted');
    try {
      const current = read('applicationsets.argoproj.io', appsetName);
      if (isDeepStrictEqual(current.spec, previous.spec)) return failed('Repin failed; original pin retained');
      if (!isDeepStrictEqual(current.spec, proposed)) return failed('Repin failed; rollback refused due to concurrent ApplicationSet change');
      patch(current, previous.spec);
      waitForRevision(plan.rollbackRevision);
      const restored = readDeployment();
      verifyReady(restored);
      if (!originalDeployment || !isDeepStrictEqual(restored.spec, originalDeployment.spec)) throw new Error('Quest rollback not verified');
      return failed('Repin failed; original revision restored and reconciliation verified');
    } catch {
      return failed('Repin failed; rollback not verified; operator intervention required');
    }
  }
}
