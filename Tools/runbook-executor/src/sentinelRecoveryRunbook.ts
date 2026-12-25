import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { parseServiceBusConnectionString, ServiceBusAdministrationClient } from '@azure/service-bus';
import { z } from 'zod';

export const SENTINEL_RECOVERY_RUNBOOK_ID = 'RB-SENTINEL-RECOVERY-001';
export const SENTINEL_RECOVERY_TARGETS = {
  'korenet-akskoreneet-sentinel': { container: 'sentinel', repository: 'korenet/sentinel' },
  'korenet-akskoreneet-sentinel-ledger-finality': { container: 'sentinel-ledger-finality', repository: 'sentinel-ledger-finality' },
  'korenet-akskoreneet-sentinel-persona': { container: 'sentinel-persona', repository: 'sentinel-persona' },
  'korenet-akskoreneet-sentinel-worker': { container: 'sentinel-worker', repository: 'korenet/sentinel-worker' },
  'sentinel-chat': { container: 'sentinel-chat', repository: 'korenet/sentinel-chat' },
  'sentinelcli': { container: 'sentinelcli', repository: 'sentinelcli' },
} as const;

const GRAPH_KEYS = ['MicrosoftGraph__TenantId', 'MicrosoftGraph__ClientId', 'MicrosoftGraph__ClientSecret'] as const;
const BUS_SETTINGS = ['SERVICEBUS_CONNECTION_STRING', 'AZURE_SERVICEBUS_CONNECTION_STRING', 'AzureServiceBus__ConnectionString', 'ConnectionStrings__ServiceBus', 'ServiceBus__ConnectionString', 'Escalation__ServiceBus__ConnectionString'];
const WORKER_ESCALATION_SETTINGS = ['Escalation__Bank__ConnectionString', 'Escalation__Gbcc__ConnectionString', 'Escalation__Kors__ConnectionString'];
const LEDGER_TARGET = 'korenet-akskoreneet-sentinel-ledger-finality';
const RECOVERY_SETTING = 'LedgerFinality__RecoveryStartup';
const parametersSchema = z.object({
  target: z.enum(['korenet-akskoreneet-sentinel', 'korenet-akskoreneet-sentinel-ledger-finality', 'korenet-akskoreneet-sentinel-persona', 'korenet-akskoreneet-sentinel-worker', 'sentinel-chat', 'sentinelcli']),
  image: z.string(),
  sourceCommit: z.string().regex(/^[a-f0-9]{40}$/),
  expectedUid: z.string().uuid(),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
  timeoutSeconds: z.number().int().min(60).max(600).default(300),
  rollbackOnFailure: z.literal(true),
  bootstrapReadiness: z.boolean().default(false),
  recoveryStartup: z.literal(true).optional(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(SENTINEL_RECOVERY_RUNBOOK_ID),
    requestedAction: z.literal('RECOVER_SENTINEL_DEPLOYMENT'),
    movesMoney: z.literal(false),
    financialExecution: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict().refine(input => input.target === LEDGER_TARGET
  ? input.recoveryStartup === true : input.recoveryStartup === undefined,
{ message: 'Recovery startup must be explicitly enabled for ledger-finality only' });

const containerSchema = z.object({
  name: z.string(), image: z.string(),
  env: z.array(z.object({ name: z.string() }).passthrough()).optional(),
  readinessProbe: z.record(z.unknown()).optional(),
}).passthrough();
const deploymentSchema = z.object({
  apiVersion: z.literal('apps/v1'), kind: z.literal('Deployment'),
  metadata: z.object({ name: z.string(), namespace: z.literal('korenet'), uid: z.string().uuid(), resourceVersion: z.string().min(1), generation: z.number().int(), deletionTimestamp: z.string().optional() }).passthrough(),
  spec: z.object({
    replicas: z.number().int().min(1), paused: z.boolean().optional(),
    selector: z.object({ matchLabels: z.record(z.string()), matchExpressions: z.array(z.unknown()).optional() }),
    template: z.object({ spec: z.object({ containers: z.array(containerSchema) }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({ observedGeneration: z.number().optional(), replicas: z.number().optional(), readyReplicas: z.number().optional(), availableReplicas: z.number().optional(), updatedReplicas: z.number().optional(), unavailableReplicas: z.number().optional() }).optional(),
});
type Deployment = z.infer<typeof deploymentSchema>;
export type SentinelCommand = (args: string[], stdin?: string) => { status: number | null; stdout: string; stderr: string };
export type SentinelRecoveryPorts = { kubectl: SentinelCommand; authenticate: (kubectl: SentinelCommand) => Promise<void> };
export type SentinelRecoveryResult = { status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string };

export function sentinelSpecSha256(value: unknown): string {
  const canonical = (item: unknown): unknown => {
    if (Array.isArray(item)) return item.map(canonical);
    if (item !== null && typeof item === 'object') {
      return Object.fromEntries(Object.entries(item).sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0).map(([key, child]) => [key, canonical(child)]));
    }
    return item;
  };
  return createHash('sha256').update(JSON.stringify(canonical(value))).digest('hex');
}

const runKubectl: SentinelCommand = (args, stdin) => {
  const result = spawnSync('kubectl', args, { input: stdin, encoding: 'utf8', timeout: args.includes('rollout') ? 630_000 : 30_000, maxBuffer: 4 * 1024 * 1024 });
  return { status: result.status, stdout: result.stdout ?? '', stderr: result.stderr ?? '' };
};

export async function authenticateSentinelCredentials(kubectl: SentinelCommand): Promise<void> {
  const readKey = (key: string): string => {
    const result = kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'get', 'secret', 'korenet-secrets', '-o', `jsonpath={.data.${key}}`]);
    if (result.status !== 0 || !result.stdout.trim()) throw new Error('required credential unavailable');
    return Buffer.from(result.stdout.trim(), 'base64').toString('utf8');
  };
  const tenant = readKey(GRAPH_KEYS[0]);
  const client = readKey(GRAPH_KEYS[1]);
  if (tenant !== 'c44685be-fd01-4433-a3b6-c46d3e11b82c' || client !== '806affba-91cf-427b-b5bd-2442e24b4961') throw new Error('Graph identity outside approved scope');
  const response = await fetch(`https://login.microsoftonline.com/${tenant}/oauth2/v2.0/token`, {
    method: 'POST', redirect: 'error',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ client_id: client, client_secret: readKey(GRAPH_KEYS[2]), grant_type: 'client_credentials', scope: 'https://graph.microsoft.com/.default' }),
    signal: AbortSignal.timeout(15_000),
  });
  if (!response.ok) throw new Error('Graph authentication failed');
  const token = await response.json() as { access_token?: unknown };
  if (typeof token.access_token !== 'string' || !token.access_token) throw new Error('Graph token absent');
  const connection = readKey('SERVICEBUS_CONNECTION_STRING');
  const properties = parseServiceBusConnectionString(connection);
  const endpoint = new URL(properties.endpoint);
  if (endpoint.protocol !== 'sb:' || endpoint.port || endpoint.username || endpoint.password
    || !['korenet-sbus-alias.servicebus.windows.net', 'korenet-prod.servicebus.windows.net'].includes(properties.fullyQualifiedNamespace)) throw new Error('Service Bus namespace outside approved scope');
  const bus = new ServiceBusAdministrationClient(connection);
  await bus.getNamespaceProperties({ abortSignal: AbortSignal.timeout(15_000) });
}

function maintenance(kubectl: SentinelCommand): void {
  for (const [kind, name] of [['deployment', 'argocd-applicationset-controller'], ['statefulset', 'argocd-application-controller']]) {
    const result = kubectl(['--context', 'akskoreneet', '-n', 'argocd', 'get', kind, name, '-o', 'json']);
    if (result.status !== 0) throw new Error('Argo controller state unavailable');
    const controller = JSON.parse(result.stdout) as { spec?: { replicas?: number; selector?: { matchLabels?: Record<string, string> } }; status?: { replicas?: number; readyReplicas?: number; observedGeneration?: number }; metadata?: { generation?: number } };
    if (controller.spec?.replicas !== 0 || (controller.status?.replicas ?? 0) !== 0 || (controller.status?.readyReplicas ?? 0) !== 0
      || !controller.metadata?.generation || controller.status?.observedGeneration !== controller.metadata.generation) throw new Error('Argo maintenance not attested');
    const labels = Object.entries(controller.spec.selector?.matchLabels ?? {});
    if (!labels.length || labels.some(([key, value]) => !/^[a-zA-Z0-9_./-]+$/.test(key) || !/^[a-zA-Z0-9_.-]+$/.test(value))) throw new Error('Argo selector unavailable');
    const pods = kubectl(['--context', 'akskoreneet', '-n', 'argocd', 'get', 'pods', '-l', labels.map(([key, value]) => `${key}=${value}`).join(','), '-o', 'json']);
    if (pods.status !== 0 || z.object({ items: z.array(z.unknown()).length(0) }).safeParse(JSON.parse(pods.stdout)).success !== true) throw new Error('Argo pods remain, including terminating pods');
  }
}

function selector(deployment: Deployment): string {
  if (deployment.spec.selector.matchExpressions?.length) throw new Error('unsupported selector');
  const labels = Object.entries(deployment.spec.selector.matchLabels);
  if (!labels.length || labels.some(([key, value]) => !/^[a-zA-Z0-9_./-]+$/.test(key) || !/^[a-zA-Z0-9_.-]+$/.test(value))) throw new Error('invalid selector');
  return labels.map(([key, value]) => `${key}=${value}`).join(',');
}

function imageHealth(deployment: Deployment, image: string, container: string, kubectl: SentinelCommand): boolean {
  const status = deployment.status;
  const replicas = deployment.spec.replicas;
  if (!status || status.observedGeneration !== deployment.metadata.generation || status.replicas !== replicas || status.readyReplicas !== replicas || status.updatedReplicas !== replicas || status.availableReplicas !== replicas || (status.unavailableReplicas ?? 0) !== 0) return false;
  const list = (resource: string) => {
    const result = kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'get', resource, '-l', selector(deployment), '-o', 'json']);
    if (result.status !== 0) throw new Error('workload evidence unavailable');
    return JSON.parse(result.stdout) as { items: Array<{ metadata: { uid: string; deletionTimestamp?: string; ownerReferences?: Array<{ uid: string; controller?: boolean }> }; spec?: { containers?: Array<{ name: string; image: string }> }; status?: { phase?: string; conditions?: Array<{ type: string; status: string }>; containerStatuses?: Array<{ name: string; ready: boolean; imageID: string }> } }> };
  };
  const owners = new Set(list('replicasets').items.filter(item => item.metadata.ownerReferences?.some(owner => owner.uid === deployment.metadata.uid && owner.controller)).map(item => item.metadata.uid));
  const pods = list('pods').items.filter(item => !item.metadata.deletionTimestamp && item.metadata.ownerReferences?.some(owner => owners.has(owner.uid) && owner.controller));
  const digest = image.slice(image.indexOf('@') + 1);
  return pods.length === replicas && pods.every(pod => pod.status?.phase === 'Running'
    && pod.status.conditions?.some(condition => condition.type === 'Ready' && condition.status === 'True')
    && pod.spec?.containers?.some(item => item.name === container && item.image === image)
    && pod.status.containerStatuses?.some(item => item.name === container && item.ready && (item.imageID.endsWith(`@${digest}`) || item.imageID === `containerd://${digest}`)));
}

export async function dispatchSentinelRecoveryRunbook(
  correlationId: string, runbookId: string, parameters: Record<string, unknown>,
  ports: SentinelRecoveryPorts = { kubectl: runKubectl, authenticate: authenticateSentinelCredentials },
): Promise<SentinelRecoveryResult> {
  let stage = 'PARAMETERS';
  let rollback = 'NOT_ATTEMPTED';
  let mutated = false;
  let baseline: Deployment | undefined;
  let candidate: Deployment['spec'] | undefined;
  const request = parametersSchema.safeParse(parameters);
  const result = (status: 'COMPLETED' | 'FAILED', detail: Record<string, unknown> = {}): SentinelRecoveryResult => ({
    status, exitCode: status === 'COMPLETED' ? 0 : 2,
    stdoutTail: JSON.stringify({ correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(), eventType: 'sentinel.recovery.result', stage, rollback, ...detail }),
    stderrTail: status === 'FAILED' ? `Sentinel recovery failed at ${stage}; rollback=${rollback}; raw command and credential output withheld` : '',
  });
  if (runbookId !== SENTINEL_RECOVERY_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !request.success) return result('FAILED');
  const input = request.data;
  const definition = SENTINEL_RECOVERY_TARGETS[input.target];
  const imagePrefix = `korenetsacr.azurecr.io/${definition.repository}@sha256:`;
  if (!input.image.startsWith(imagePrefix) || !/^[a-f0-9]{64}$/.test(input.image.slice(imagePrefix.length))) return result('FAILED');
  const read = (): Deployment => {
    const response = ports.kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'get', 'deployment', input.target, '-o', 'json']);
    if (response.status !== 0) throw new Error('deployment unavailable');
    const deployment = deploymentSchema.parse(JSON.parse(response.stdout));
    if (deployment.metadata.name !== input.target || deployment.metadata.uid !== input.expectedUid || deployment.metadata.deletionTimestamp || deployment.spec.paused) throw new Error('deployment identity or state mismatch');
    return deployment;
  };
  const patch = (current: Deployment, spec: Deployment['spec'], dryRun = false) => {
    const operations = [
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: '/spec', value: current.spec },
      { op: 'replace', path: '/spec/template', value: spec.template },
    ];
    const args = ['--context', 'akskoreneet', '-n', 'korenet', 'patch', 'deployment', input.target, '--type=json', `--patch=${JSON.stringify(operations)}`];
    if (dryRun) args.push('--dry-run=server');
    return ports.kubectl(args);
  };
  try {
    stage = 'BASELINE';
    baseline = read();
    if (sentinelSpecSha256(baseline.spec) !== input.expectedSpecSha256) throw new Error('baseline drift');
    selector(baseline);
    candidate = structuredClone(baseline.spec);
    const containers = candidate.template.spec.containers.filter(item => item.name === definition.container);
    if (containers.length !== 1) throw new Error('target container ambiguous');
    const container = containers[0];
    if (input.bootstrapReadiness) {
      const ledgerFinality = input.target === 'korenet-akskoreneet-sentinel-ledger-finality';
      if (!ledgerFinality && input.target !== 'korenet-akskoreneet-sentinel-persona'
        && input.target !== 'korenet-akskoreneet-sentinel-worker') throw new Error('readiness bootstrap not verified for target');
      if (container.readinessProbe && Object.keys(container.readinessProbe).length > 0) throw new Error('existing readiness must not be overwritten');
      container.readinessProbe = {
        httpGet: { path: ledgerFinality ? '/health' : '/health/ready', port: 8080, scheme: 'HTTP' },
        initialDelaySeconds: 10, periodSeconds: 5, timeoutSeconds: ledgerFinality ? 3 : 7,
        successThreshold: 1, failureThreshold: 3,
      };
    }
    if (!container.readinessProbe || Object.keys(container.readinessProbe).length === 0) throw new Error('target container readiness absent');
    const env = container.env ?? [];
    if (new Set(env.map(item => item.name)).size !== env.length) throw new Error('duplicate environment settings');
    if (input.target === LEDGER_TARGET) {
      if (env.some(item => item.name !== RECOVERY_SETTING
        && item.name.replace(/__/g, ':').toLowerCase() === 'ledgerfinality:recoverystartup')) throw new Error('ambiguous recovery setting');
      if (container.command !== undefined || container.args !== undefined) throw new Error('ledger entrypoint overrides are not verified for recovery');
    }
    const busSettings = input.target === 'korenet-akskoreneet-sentinel-worker'
      ? [...BUS_SETTINGS, ...WORKER_ESCALATION_SETTINGS] : BUS_SETTINGS;
    const refs = [...GRAPH_KEYS.map(key => ({ name: key, key })), ...busSettings.map(name => ({ name, key: 'SERVICEBUS_CONNECTION_STRING' }))];
    container.env = [...env.filter(item => !refs.some(ref => ref.name === item.name)), ...refs.map(ref => ({ name: ref.name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: ref.key, optional: false } } }))];
    if (input.target === LEDGER_TARGET) {
      container.env = [...container.env.filter(item => item.name !== RECOVERY_SETTING), { name: RECOVERY_SETTING, value: 'true' }];
    }
    container.image = input.image;
    stage = 'ARGO_MAINTENANCE';
    maintenance(ports.kubectl);
    stage = 'CREDENTIAL_AUTHENTICATION';
    await ports.authenticate(ports.kubectl);
    stage = 'SERVER_DRY_RUN';
    if (patch(baseline, candidate, true).status !== 0) throw new Error('server dry-run rejected');
    if (!input.execute) return result('COMPLETED', { mode: 'DRY_RUN', target: input.target, image: input.image, sourceCommit: input.sourceCommit, candidateSpecSha256: sentinelSpecSha256(candidate), runtimeHealth: 'NOT_VERIFIED' });
    stage = 'PRE_APPLY';
    maintenance(ports.kubectl);
    const current = read();
    if (sentinelSpecSha256(current.spec) !== input.expectedSpecSha256) throw new Error('concurrent baseline change');
    stage = 'APPLY';
    mutated = true;
    if (patch(current, candidate).status !== 0) throw new Error('patch failed or response ambiguous');
    stage = 'ROLLOUT';
    if (ports.kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'rollout', 'status', `deployment/${input.target}`, `--timeout=${input.timeoutSeconds}s`]).status !== 0) throw new Error('rollout failed');
    stage = 'VERIFY';
    const observed = read();
    if (sentinelSpecSha256(observed.spec) !== sentinelSpecSha256(candidate) || !imageHealth(observed, input.image, definition.container, ports.kubectl)) throw new Error('image or readiness evidence mismatch');
    return result('COMPLETED', { mode: 'APPLIED', target: input.target, image: input.image, sourceCommit: input.sourceCommit, podReadiness: 'VERIFIED', applicationFunctionality: 'NOT_ATTESTED', gitOpsResume: 'REQUIRES_MATCHING_REVIEWED_DESIRED_STATE' });
  } catch {
    if (mutated && baseline && candidate) {
      rollback = 'FAILED';
      try {
        maintenance(ports.kubectl);
        const current = read();
        const currentHash = sentinelSpecSha256(current.spec);
        if (currentHash === input.expectedSpecSha256) rollback = 'BASELINE_UNCHANGED';
        else if (currentHash === sentinelSpecSha256(candidate) && input.target === LEDGER_TARGET) {
          rollback = 'BLOCKED_UNVERIFIED_RECOVERY_BASELINE';
        }
        else if (currentHash === sentinelSpecSha256(candidate)) {
          if (patch(current, baseline.spec).status !== 0) throw new Error('rollback patch failed');
          rollback = sentinelSpecSha256(read().spec) === input.expectedSpecSha256 ? 'BASELINE_RESTORED_HEALTH_UNVERIFIED' : 'FAILED';
        } else rollback = 'BLOCKED_CONCURRENT_CHANGE';
      } catch {
        rollback = 'FAILED';
      }
    }
    return result('FAILED');
  }
}