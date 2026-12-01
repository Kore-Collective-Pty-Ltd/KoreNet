import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

export const CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID = 'RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1';
export const SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID = 'RB-SA-BANKING-MODULE-IMAGE-RESTORE-001';
export const SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID = 'RB-SA-IMAGE-RESTORE-WAVE-001';
export const SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID = 'RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001';
export const OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID = 'RB-OMEGA-ENGINE-IMAGE-ROLLOUT-001';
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
  'omega-engine': ['akskoreneet', 'default', 'omega-engine'],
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
    orderedRepairs: true,
  },
  [SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID]: {
    targets: ['sa-cryptohost'],
    signedBaselineRequired: true,
  },
  [OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID]: {
    targets: ['omega-engine'],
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
type TargetName = keyof typeof targets;
// Public target keys published in config/runbooks/RB-SA-IMAGE-RESTORE-WAVE-001.yaml.
const publicTargetAliases: Readonly<Record<string, TargetName>> = {
  lickcli: 'sa-lickcli',
  'cryptohostservice-module': 'sa-cryptohostservice-module',
  'microsoftfabric-integration': 'sa-microsoftfabric-integration',
};
const targetName = z.string().transform((value, context): TargetName => {
  const resolved = publicTargetAliases[value] ?? value;
  if (!Object.prototype.hasOwnProperty.call(targets, resolved)) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: 'unknown target' });
    return z.NEVER;
  }
  return resolved as TargetName;
});
const executorCluster = 'akskoreneet';
const executorNamespace = 'korenet-copilot';
// Local/operator runs use the named kubeconfig context. Inside the executor pod
// there is no kubeconfig: only the executor's own cluster is reachable via its
// in-cluster service account; any other cluster fails closed before kubectl.
export function executorClusterConnectionArgs(
  kubeContext: string,
  environment: NodeJS.ProcessEnv = process.env,
  readNamespace: () => string = () => readFileSync('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8'),
): string[] {
  if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT']) return ['--context', kubeContext];
  let podNamespace = '';
  try { podNamespace = readNamespace().trim(); } catch { podNamespace = ''; }
  if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] || podNamespace !== executorNamespace) {
    throw new Error('Invalid executor pod environment');
  }
  if (kubeContext !== executorCluster) {
    throw new Error(`KUBE_CONTEXT_UNAVAILABLE: ${kubeContext} is not reachable from the executor pod; run from an operator context with ${kubeContext} credentials`);
  }
  return ['--kubeconfig=/dev/null'];
}
const repairEntry = z.object({
  target: targetName,
  container: name,
  image: imageReference,
  expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^[0-9]+$/),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
}).strict();
const schema = z.object({
  target: targetName.optional(),
  repairs: z.array(repairEntry).min(1).optional(),
  execute: z.boolean().default(false),
  container: name.optional(),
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
    z.object({
      runbookId: z.literal(OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID),
      requestedAction: z.literal('ROLLOUT_OMEGA_ENGINE_IMAGE'),
      ...signedIntentFlags,
    }).strict(),
  ]),
}).strict().superRefine((value, context) => {
  const single = value.target !== undefined;
  const ordered = value.repairs !== undefined;
  if (single === ordered) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: 'exactly one of target or repairs is required' });
    return;
  }
  if (single && !value.container) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: 'container is required for a single-target repair' });
  }
  if (ordered && (value.container !== undefined || value.image !== undefined || value.serviceAccount !== undefined ||
      value.imagePullSecrets !== undefined || value.expectedDeploymentUid !== undefined ||
      value.expectedResourceVersion !== undefined || value.expectedSpecSha256 !== undefined ||
      Object.keys(value.secretEnvironment).length > 0 || Object.keys(value.configMapVolumes).length > 0)) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: 'per-target repair fields must be declared inside repairs entries' });
  }
});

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

type RepairUnit = {
  target: keyof typeof targets;
  container: string;
  image?: string;
  secretEnvironment: Record<string, z.infer<typeof reference>>;
  configMapVolumes: Record<string, string>;
  serviceAccount?: string;
  imagePullSecrets?: string[];
  expectedDeploymentUid?: string;
  expectedResourceVersion?: string;
  expectedSpecSha256?: string;
};

export function dispatchClusterWorkloadRepairRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>,
): ClusterRepairResult {
  const failed = (reason: string): ClusterRepairResult => ({
    status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, runbookId }), stderrTail: reason,
  });
  const config = (runbooks as Record<string, { targets: readonly string[]; signedBaselineRequired: boolean; orderedRepairs?: boolean }>)[runbookId];
  const parsed = schema.safeParse(parameters);
  if (!config || !z.string().uuid().safeParse(correlationId).success || !parsed.success ||
      parsed.data.executionIntentObject.runbookId !== runbookId) {
    return failed('Invalid repair request');
  }
  const plan = parsed.data;
  let units: RepairUnit[];
  if (plan.repairs) {
    if (!config.orderedRepairs || plan.repairs.some((entry) => !config.targets.includes(entry.target))) {
      return failed('Invalid repair request');
    }
    units = plan.repairs.map((entry) => ({ ...entry, secretEnvironment: {}, configMapVolumes: {} }));
  } else {
    if (!plan.target || !plan.container || !config.targets.includes(plan.target)) return failed('Invalid repair request');
    units = [{
      target: plan.target, container: plan.container, image: plan.image,
      secretEnvironment: plan.secretEnvironment, configMapVolumes: plan.configMapVolumes,
      serviceAccount: plan.serviceAccount, imagePullSecrets: plan.imagePullSecrets,
      expectedDeploymentUid: plan.expectedDeploymentUid, expectedResourceVersion: plan.expectedResourceVersion,
      expectedSpecSha256: plan.expectedSpecSha256,
    }];
  }
  if (runbookId === SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID && units.some((unit) =>
    unit.image || unit.serviceAccount || Object.keys(unit.secretEnvironment).length || Object.keys(unit.configMapVolumes).length ||
    !isDeepStrictEqual(unit.imagePullSecrets, ['korenetsacr-secret']))) {
    return failed('Pull-secret repair is reference-only');
  }
  if (config.signedBaselineRequired &&
      (!plan.tenantId ||
        units.some((unit) => !unit.expectedDeploymentUid || !unit.expectedResourceVersion || !unit.expectedSpecSha256))) {
    return failed('Invalid repair request');
  }
  if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return failed('Confirmation mismatch');
  const repairOne = (unit: RepairUnit): ClusterRepairResult => {
    const [context, namespace, deployment] = targets[unit.target];
    const allowedEnvironment = unit.target === 'sa-api'
      ? ['ConnectionStrings__ServiceBus', 'AZURE_SERVICEBUS_CONNECTION_STRING'] : [];
    if (Object.keys(unit.secretEnvironment).some((key) => !allowedEnvironment.includes(key))) return failed('Environment repair outside approved scope');
    if (!unit.image && !unit.serviceAccount && !unit.imagePullSecrets && !Object.keys(unit.secretEnvironment).length && !Object.keys(unit.configMapVolumes).length) {
      return failed('Empty repair plan');
    }
    let connection: string[];
    try {
      connection = executorClusterConnectionArgs(context);
    } catch (error) {
      return failed(error instanceof Error ? error.message : 'Invalid executor pod environment');
    }
    const run = (args: string[], timeout = 60_000): string => {
      const result = spawnSync('kubectl', [...connection, '-n', namespace, ...args], {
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
    // Server-side Table output returns metadata + TYPE/DATA columns only, so
    // registry credentials in .data are never fetched. The API server enforces
    // the matching .dockerconfigjson/.dockercfg key for these Secret types.
    const isRegistrySecret = (resource: string): boolean => {
      const [secretName, secretType, dataCount] = run(['get', 'secret', resource, '--no-headers']).trim().split(/\s+/);
      return secretName === resource && Number(dataCount) > 0 &&
        (secretType === 'kubernetes.io/dockerconfigjson' || secretType === 'kubernetes.io/dockercfg');
    };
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
        if (previous.metadata.uid !== unit.expectedDeploymentUid ||
            previous.metadata.resourceVersion !== unit.expectedResourceVersion ||
            hashApprovalParameters(previous.spec) !== unit.expectedSpecSha256) return failed('Deployment baseline mismatch');
      }
      proposed = JSON.parse(JSON.stringify(previous.spec.template)) as Template;
      const container = proposed.spec.containers.find((item) => item.name === unit.container);
      if (!container) return failed('Container not found');
      if (unit.image) container.image = unit.image;
      for (const [variable, ref] of Object.entries(unit.secretEnvironment)) {
        if (!keys('secret', ref.name).includes(ref.key)) throw new Error('Required Secret key missing');
        container.env = (container.env ?? []).filter((entry) => entry.name !== variable);
        container.env.push({ name: variable, valueFrom: { secretKeyRef: { ...ref, optional: false } } });
      }
      for (const [volumeName, resource] of Object.entries(unit.configMapVolumes)) {
        const volume = proposed.spec.volumes?.find((item) => item.name === volumeName);
        if (!volume?.configMap) throw new Error('Existing ConfigMap volume required');
        const availableKeys = keys('configmap', resource);
        if (volume.configMap.items?.some((item) => !availableKeys.includes(item.key))) throw new Error('Required ConfigMap key missing');
        volume.configMap = { ...volume.configMap, name: resource, optional: false };
      }
      if (unit.serviceAccount) {
        run(['get', 'serviceaccount', unit.serviceAccount, '-o', 'name']);
        proposed.spec.serviceAccountName = unit.serviceAccount;
      }
      if (unit.imagePullSecrets) {
        for (const resource of unit.imagePullSecrets) {
          if (!isRegistrySecret(resource)) throw new Error('Registry Secret key missing');
        }
        proposed.spec.imagePullSecrets = unit.imagePullSecrets.map((resource) => ({ name: resource }));
      }
      patch(previous, proposed, true);
      const summary = { correlationId, runbookId, target: unit.target, context, namespace, deployment, mode: plan.execute ? 'EXECUTE' : 'DRY_RUN' };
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
  };
  if (!plan.repairs) return repairOne(units[0]);
  const mode = plan.execute ? 'EXECUTE' : 'DRY_RUN';
  const results: unknown[] = [];
  const completedTargets: string[] = [];
  for (let index = 0; index < units.length; index += 1) {
    const outcome = repairOne(units[index]);
    if (outcome.status !== 'COMPLETED') {
      return {
        status: 'FAILED', exitCode: 1,
        stdoutTail: JSON.stringify({ correlationId, runbookId, mode, results, completedTargets, failedIndex: index, failedTarget: units[index].target }),
        stderrTail: outcome.stderrTail,
      };
    }
    completedTargets.push(units[index].target);
    try { results.push(JSON.parse(outcome.stdoutTail)); } catch { results.push({ target: units[index].target }); }
  }
  return {
    status: 'COMPLETED', exitCode: 0,
    stdoutTail: JSON.stringify({ correlationId, runbookId, mode, results, completedTargets }),
    stderrTail: '',
  };
}
