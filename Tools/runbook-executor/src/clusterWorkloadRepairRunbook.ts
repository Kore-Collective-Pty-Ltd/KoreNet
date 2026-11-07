import { spawnSync } from 'node:child_process';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

export const CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID = 'RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1';
export const SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID = 'RB-SA-BANKING-MODULE-IMAGE-RESTORE-001';
export const SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID = 'RB-SA-IMAGE-RESTORE-WAVE-001';
export const SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID = 'RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001';
const saBanksContext = 'aks-korenet-banks-southafricanorth';
const targets = {
  'sa-api': [saBanksContext, 'korenet', 'korenet-api'],
  'sa-umbrella-api': [saBanksContext, 'korenet', 'umbrella-api'],
  'sa-umbrella-dashboard': [saBanksContext, 'korenet', 'umbrella-dashboard'],
  'sa-evidence-worker': [saBanksContext, 'korenet', 'umbrella-evidence-worker'],
  'sa-pdf-renderer': [saBanksContext, 'korenet', 'umbrella-pdf-renderer'],
  'sa-snapshotter': [saBanksContext, 'korenet', 'umbrella-snapshotter'],
  'san2-escrow': ['akskoreneet-san-2', 'default', 'escrow'],
  'san2-customer-portal': ['akskoreneet-san-2', 'korenet', 'korenet-akskoreneet-customer-portal'],
  'san2-licksovereign': ['akskoreneet-san-2', 'korenet', 'licksovereign'],
  'sa-banking-module': [saBanksContext, 'default', 'banking-module'],
  'sa-lickcli': [saBanksContext, 'korenet', 'lickcli'],
  'sa-cryptohostservice-module': [saBanksContext, 'korenet', 'cryptohostservice-module'],
  'sa-microsoftfabric-integration': [saBanksContext, 'korenet', 'korenet-umbrella-microsoftfabric-integration'],
  'sa-cryptohost': [saBanksContext, 'korenet', 'korenet-umbrella-cryptohost'],
} as const;
const runbooks = {
  [CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID]: {
    targets: ['sa-api', 'sa-umbrella-api', 'sa-umbrella-dashboard', 'sa-evidence-worker', 'sa-pdf-renderer',
      'sa-snapshotter', 'san2-escrow', 'san2-customer-portal', 'san2-licksovereign'],
    signedBaselineRequired: false,
  },
  [SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID]: {
    targets: ['sa-banking-module'],
    signedBaselineRequired: true,
  },
  [SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID]: {
    targets: ['sa-lickcli', 'sa-cryptohostservice-module', 'sa-microsoftfabric-integration'],
    signedBaselineRequired: true,
  },
  [SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID]: {
    targets: ['sa-cryptohost'],
    signedBaselineRequired: true,
  },
} as const;
const name = z.string().regex(/^[a-z0-9][a-z0-9.-]{0,252}$/);
const reference = z.object({ name, key: z.string().regex(/^[A-Za-z0-9._-]{1,253}$/) }).strict();
const imageReference = z.string().regex(
  /^korenetsacr\.azurecr\.io\/[a-z0-9._/-]+(:[A-Za-z0-9_][A-Za-z0-9._-]{0,127})?@sha256:[a-f0-9]{64}$/);
const signedIntentFlags = {
  movesMoney: z.literal(false),
  verificationOnly: z.literal(false).optional(),
  enablesPaymentRails: z.literal(false),
  changesPermissions: z.literal(false),
  changesSecrets: z.literal(false),
};
const schema = z.object({
  target: z.enum(Object.keys(targets) as [keyof typeof targets, ...(keyof typeof targets)[]]),
  execute: z.boolean().default(false),
  container: name,
  tenantId: z.string().uuid().optional(),
  image: imageReference.optional(),
  secretEnvironment: z.record(reference).default({}),
  configMapVolumes: z.record(name).default({}),
  serviceAccount: name.optional(),
  imagePullSecrets: z.array(name).min(1).max(4).optional(),
  expectedDeploymentUid: z.string().uuid().optional(),
  expectedResourceVersion: z.string().regex(/^[0-9]+$/).optional(),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/).optional(),
  executionIntentObject: z.union([
    z.object({
      runbookId: z.literal(CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID),
      requestedAction: z.literal('REPAIR_SOUTH_AFRICA_WORKLOAD'),
      movesMoney: z.literal(false),
      verificationOnly: z.literal(false),
    }).strict(),
    z.object({
      runbookId: z.literal(SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID),
      requestedAction: z.literal('RESTORE_SA_BANKING_MODULE_IMAGE'),
      ...signedIntentFlags,
    }).strict(),
    z.object({
      runbookId: z.literal(SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID),
      requestedAction: z.literal('RESTORE_SA_WORKLOAD_IMAGES_WAVE1'),
      ...signedIntentFlags,
    }).strict(),
    z.object({
      runbookId: z.literal(SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID),
      requestedAction: z.literal('RESTORE_SA_CRYPTOHOST_IMAGEPULLSECRET_REFERENCE'),
      ...signedIntentFlags,
    }).strict(),
  ]),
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
  metadata: {
    resourceVersion: string; generation: number; uid?: string;
    deletionTimestamp?: string | null;
    annotations?: Record<string, string>; labels?: Record<string, string>;
  };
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
  const config = (runbooks as Record<string, { targets: readonly string[]; signedBaselineRequired: boolean }>)[runbookId];
  const parsed = schema.safeParse(parameters);
  if (!config || !z.string().uuid().safeParse(correlationId).success || !parsed.success ||
      parsed.data.executionIntentObject.runbookId !== runbookId ||
      !config.targets.includes(parsed.data.target)) {
    return failed('Invalid repair request');
  }
  const plan = parsed.data;
  if (config.signedBaselineRequired &&
      (!plan.tenantId || !plan.expectedDeploymentUid || !plan.expectedResourceVersion || !plan.expectedSpecSha256)) {
    return failed('Invalid repair request');
  }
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
    if (config.signedBaselineRequired) {
      if (previous.metadata.deletionTimestamp ||
          previous.metadata.annotations?.['argocd.argoproj.io/tracking-id'] ||
          previous.metadata.labels?.['argocd.argoproj.io/instance']) return failed('GitOps-owned or terminating deployment');
      if (previous.metadata.uid !== plan.expectedDeploymentUid ||
          previous.metadata.resourceVersion !== plan.expectedResourceVersion ||
          hashApprovalParameters(previous.spec) !== plan.expectedSpecSha256) return failed('Deployment baseline mismatch');
    }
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