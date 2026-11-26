import { spawnSync } from 'node:child_process';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

export const CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID = 'RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1';
const targets = {
  'sa-api': ['aks-korenet-banks-southafricanorth', 'korenet', 'korenet-api'],
  'sa-umbrella-api': ['aks-korenet-banks-southafricanorth', 'korenet', 'umbrella-api'],
  'sa-umbrella-dashboard': ['aks-korenet-banks-southafricanorth', 'korenet', 'umbrella-dashboard'],
  'sa-evidence-worker': ['aks-korenet-banks-southafricanorth', 'korenet', 'umbrella-evidence-worker'],
  'sa-pdf-renderer': ['aks-korenet-banks-southafricanorth', 'korenet', 'umbrella-pdf-renderer'],
  'sa-snapshotter': ['aks-korenet-banks-southafricanorth', 'korenet', 'umbrella-snapshotter'],
  'san2-escrow': ['akskoreneet-san-2', 'default', 'escrow'],
  'san2-customer-portal': ['akskoreneet-san-2', 'korenet', 'korenet-akskoreneet-customer-portal'],
  'san2-licksovereign': ['akskoreneet-san-2', 'korenet', 'licksovereign'],
} as const;
const name = z.string().regex(/^[a-z0-9][a-z0-9.-]{0,252}$/);
const reference = z.object({ name, key: z.string().regex(/^[A-Za-z0-9._-]{1,253}$/) }).strict();
const schema = z.object({
  target: z.enum(Object.keys(targets) as [keyof typeof targets, ...(keyof typeof targets)[]]),
  execute: z.boolean().default(false),
  container: name,
  image: z.string().regex(/^korenetsacr\.azurecr\.io\/[a-z0-9._/-]+@sha256:[a-f0-9]{64}$/).optional(),
  secretEnvironment: z.record(reference).default({}),
  configMapVolumes: z.record(name).default({}),
  serviceAccount: name.optional(),
  imagePullSecrets: z.array(name).min(1).max(4).optional(),
  executionIntentObject: z.object({
    runbookId: z.literal(CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID),
    requestedAction: z.literal('REPAIR_SOUTH_AFRICA_WORKLOAD'),
    movesMoney: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict();

type Template = {
  metadata?: Record<string, unknown>;
  spec: {
    containers: Array<{ name: string; image: string; env?: Array<{ name: string; value?: string; valueFrom?: unknown }> }>;
    volumes?: Array<{ name: string; configMap?: { name: string; optional?: boolean; items?: Array<{ key: string }> } }>;
    serviceAccountName?: string;
    imagePullSecrets?: Array<{ name: string }>;
  };
};
type Deployment = {
  metadata: { resourceVersion: string; generation: number };
  spec: { replicas?: number; template: Template };
  status?: { observedGeneration?: number; updatedReplicas?: number; readyReplicas?: number; availableReplicas?: number; replicas?: number };
};
export type ClusterRepairResult = { status: string; exitCode: number; stdoutTail: string; stderrTail: string };

export function dispatchClusterWorkloadRepairRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>,
): ClusterRepairResult {
  const failed = (reason: string): ClusterRepairResult => ({
    status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, runbookId }), stderrTail: reason,
  });
  const parsed = schema.safeParse(parameters);
  if (runbookId !== CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !parsed.success) {
    return failed('Invalid repair request');
  }
  const plan = parsed.data;
  if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return failed('Confirmation mismatch');
  const [context, namespace, deployment] = targets[plan.target];
  const allowedEnvironment = plan.target === 'sa-api'
    ? ['ConnectionStrings__ServiceBus', 'AZURE_SERVICEBUS_CONNECTION_STRING'] : [];
  if (Object.keys(plan.secretEnvironment).some((key) => !allowedEnvironment.includes(key))) return failed('Environment repair outside approved scope');
  if (!plan.image && !plan.serviceAccount && !plan.imagePullSecrets && !Object.keys(plan.secretEnvironment).length && !Object.keys(plan.configMapVolumes).length) {
    return failed('Empty repair plan');
  }
  const run = (args: string[], timeout = 60_000): string => {
    const result = spawnSync('kubectl', ['--context', context, '-n', namespace, ...args], {
      encoding: 'utf8', timeout, maxBuffer: 4 * 1024 * 1024,
      env: { ...process.env, KORENET_CORRELATION_ID: correlationId, KORENET_RUNBOOK_ID: runbookId },
    });
    if (result.error || result.status !== 0) throw new Error(`kubectl ${args[0]} ${args[1]} failed`);
    return String(result.stdout ?? '');
  };
  const read = (): Deployment => {
    const document = JSON.parse(run(['get', 'deployment', deployment, '-o', 'json'])) as Deployment;
    if (!document.metadata?.resourceVersion || !document.spec?.template?.spec?.containers?.length) throw new Error('Invalid deployment response');
    return document;
  };
  const keys = (kind: string, resource: string): string[] => run([
    'get', kind, resource, '-o', 'go-template={{range $key, $value := .data}}{{$key}}{{"\n"}}{{end}}',
  ]).split(/\r?\n/).filter(Boolean);
  const patch = (current: Deployment, template: Template, dryRun = false): void => {
    run(['patch', 'deployment', deployment, '--type=json', '--patch', JSON.stringify([
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: '/spec/template', value: current.spec.template },
      { op: 'replace', path: '/spec/template', value: template },
    ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
  };
  const healthy = (document: Deployment): boolean => {
    const desired = document.spec.replicas ?? 1;
    const status = document.status;
    return desired > 0 && !!status && (status.observedGeneration ?? 0) >= document.metadata.generation &&
      status.replicas === desired && status.updatedReplicas === desired && status.readyReplicas === desired && status.availableReplicas === desired;
  };
  let previous: Deployment | undefined;
  let proposed: Template | undefined;
  let attempted = false;
  try {
    previous = read();
    if ((previous.spec.replicas ?? 1) < 1) return failed('Refusing dormant deployment');
    proposed = JSON.parse(JSON.stringify(previous.spec.template)) as Template;
    const container = proposed.spec.containers.find((item) => item.name === plan.container);
    if (!container) return failed('Container not found');
    if (plan.image) container.image = plan.image;
    for (const [variable, ref] of Object.entries(plan.secretEnvironment)) {
      if (!keys('secret', ref.name).includes(ref.key)) throw new Error('Required Secret key missing');
      container.env = (container.env ?? []).filter((entry) => entry.name !== variable);
      container.env.push({ name: variable, valueFrom: { secretKeyRef: { ...ref, optional: false } } });
    }
    for (const [volumeName, resource] of Object.entries(plan.configMapVolumes)) {
      const volume = proposed.spec.volumes?.find((item) => item.name === volumeName);
      if (!volume?.configMap) throw new Error('Existing ConfigMap volume required');
      const availableKeys = keys('configmap', resource);
      if (volume.configMap.items?.some((item) => !availableKeys.includes(item.key))) throw new Error('Required ConfigMap key missing');
      volume.configMap = { ...volume.configMap, name: resource, optional: false };
    }
    if (plan.serviceAccount) {
      run(['get', 'serviceaccount', plan.serviceAccount, '-o', 'name']);
      proposed.spec.serviceAccountName = plan.serviceAccount;
    }
    if (plan.imagePullSecrets) {
      for (const resource of plan.imagePullSecrets) {
        if (!keys('secret', resource).some((key) => key === '.dockerconfigjson' || key === '.dockercfg')) throw new Error('Registry Secret key missing');
      }
      proposed.spec.imagePullSecrets = plan.imagePullSecrets.map((resource) => ({ name: resource }));
    }
    patch(previous, proposed, true);
    const summary = { correlationId, runbookId, context, namespace, deployment, mode: plan.execute ? 'EXECUTE' : 'DRY_RUN' };
    if (!plan.execute) return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify(summary), stderrTail: '' };
    attempted = true;
    patch(previous, proposed);
    run(['rollout', 'status', `deployment/${deployment}`, '--timeout=600s'], 660_000);
    const current = read();
    if (!isDeepStrictEqual(current.spec.template, proposed) || !healthy(current)) throw new Error('Post-repair verification failed');
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify(summary), stderrTail: '' };
  } catch (error) {
    const reason = error instanceof Error ? error.message : 'Repair failed';
    if (!attempted || !previous || !proposed) return failed(reason);
    try {
      const current = read();
      if (isDeepStrictEqual(current.spec.template, previous.spec.template)) return failed(`${reason}; original template retained`);
      if (!isDeepStrictEqual(current.spec.template, proposed)) return failed(`${reason}; rollback refused: concurrent template change`);
      patch(current, previous.spec.template);
      const restored = read();
      if (!isDeepStrictEqual(restored.spec.template, previous.spec.template)) return failed(`${reason}; rollback verification failed`);
      return failed(`${reason}; original template restored; baseline may remain unhealthy`);
    } catch {
      return failed(`${reason}; rollback failed; operator intervention required`);
    }
  }
}
