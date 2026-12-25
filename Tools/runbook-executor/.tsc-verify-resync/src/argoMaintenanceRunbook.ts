import { spawnSync } from 'node:child_process';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { repairKubectlConnectionArgs } from './korsPrerequisiteRepairRunbook';

export const ARGO_MAINTENANCE_RUNBOOK_ID = 'RB-KORS-ARGO-MAINTENANCE-001';
export const maintenanceResources = {
  application: 'korenet-akskoreneet',
  applicationSet: 'korenet-umbrella-multicluster',
  state: 'kors-argo-maintenance-state',
} as const;
const namespace = 'argocd';
const sha = z.string().regex(/^[a-f0-9]{40}$/);
const record = z.record(z.unknown());
const parametersSchema = z.object({
  execute: z.boolean().default(false),
  action: z.enum(['ENTER', 'RESTORE']),
  windowId: z.string().uuid(),
  expectedRevision: sha,
  supervisedRestorationAcknowledged: z.literal(true),
  executionIntentObject: z.object({
    runbookId: z.literal(ARGO_MAINTENANCE_RUNBOOK_ID),
    requestedAction: z.literal('MAINTAIN_KORS_ARGO_RECONCILIATION'),
    movesMoney: z.literal(false),
    financialExecution: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const resourceSchema = z.object({
  metadata: z.object({
    name: z.string(), namespace: z.literal(namespace), uid: z.string().uuid(), resourceVersion: z.string().min(1),
    ownerReferences: z.array(z.object({ uid: z.string(), kind: z.string(), name: z.string() }).passthrough()).optional(),
  }).passthrough(),
  spec: record.optional(), data: z.record(z.string()).optional(),
  operation: z.unknown().optional(), status: record.optional(),
}).passthrough();
type Resource = z.infer<typeof resourceSchema>;
const fieldSchema = z.object({ present: z.boolean(), value: z.unknown().optional() }).strict();
type Field = z.infer<typeof fieldSchema>;
const snapshotSchema = z.object({
  version: z.literal(1), windowId: z.string().uuid(), correlationId: z.string().uuid(),
  revision: sha, startedAt: z.string().datetime(), deadline: z.string().datetime(),
  phase: z.enum(['PREPARED', 'ACTIVE', 'RESTORED']),
  applicationUid: z.string().uuid(), applicationSetUid: z.string().uuid(),
  applicationSpec: record, applicationSetSpec: record,
  automatic: fieldSchema, exceptions: fieldSchema,
}).strict();
type Snapshot = z.infer<typeof snapshotSchema>;
type Patch = { op: string; path: string; value?: unknown };
export type MaintenanceDependencies = {
  run: (args: string[], input?: string) => string;
  now: () => Date;
};
export type MaintenanceResult = { status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string };

const defaults: MaintenanceDependencies = {
  now: () => new Date(),
  run: (args, input) => {
    const result = spawnSync('kubectl', [...repairKubectlConnectionArgs(), '--request-timeout=20s', ...args], {
      input, encoding: 'utf8', timeout: 30_000, maxBuffer: 4 * 1024 * 1024,
    });
    if (result.error || result.status !== 0) throw new Error('Kubernetes operation failed');
    return result.stdout;
  },
};
function copy<Value>(value: Value): Value { return JSON.parse(JSON.stringify(value)) as Value; }
function field(object: Record<string, unknown>, key: string): Field {
  return Object.prototype.hasOwnProperty.call(object, key) ? { present: true, value: object[key] } : { present: false };
}
function writeField(object: Record<string, unknown>, key: string, original: Field): void {
  if (original.present) object[key] = original.value;
  else delete object[key];
}
function withoutAutomatic(spec: Record<string, unknown>): Record<string, unknown> {
  const result = copy(spec);
  const policy = record.parse(result.syncPolicy);
  delete policy.automated;
  result.syncPolicy = policy;
  return result;
}
function withException(spec: Record<string, unknown>): Record<string, unknown> {
  const result = copy(spec);
  const entries = z.array(record).parse(result.ignoreApplicationDifferences ?? []);
  if (entries.some(entry => entry.name === maintenanceResources.application || !entry.name)) {
    throw new Error('Existing exception overlaps this application');
  }
  result.ignoreApplicationDifferences = [...entries, {
    name: maintenanceResources.application, jsonPointers: ['/spec/syncPolicy/automated'],
  }];
  return result;
}

export function dispatchArgoMaintenanceRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, dependencies: MaintenanceDependencies = defaults,
): MaintenanceResult {
  let stage = 'validation';
  let snapshot: Snapshot | undefined;
  let writesAttempted = false;
  const parsed = parametersSchema.safeParse(parameters);
  const summary = (details: Record<string, unknown>) => JSON.stringify({
    correlationId, causationId: correlationId, runbookId,
    timestampUtc: dependencies.now().toISOString(), eventType: 'kors.argo.maintenance', ...details,
  });
  const fail = (recovery: string): MaintenanceResult => ({
    status: 'FAILED', exitCode: 1,
    stdoutTail: summary({ stage, recovery, windowId: snapshot?.windowId, deadline: snapshot?.deadline }),
    stderrTail: `Maintenance failed at ${stage}; recovery=${recovery}. Inspect named resources before retrying.`,
  });
  if (!parsed.success || runbookId !== ARGO_MAINTENANCE_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success) return fail('not-needed');
  const plan = parsed.data;
  if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return fail('confirmation-required');
  const read = (kind: string, name: string): Resource => {
    const document = resourceSchema.parse(JSON.parse(dependencies.run(['-n', namespace, 'get', kind, name, '-o', 'json'])));
    if (document.metadata.name !== name) throw new Error('Resource name mismatch');
    return document;
  };
  const readState = () => read('configmap', maintenanceResources.state);
  const load = (state: Resource): Snapshot | undefined => {
    const value = state.data?.['window.json'];
    return value ? snapshotSchema.parse(JSON.parse(value)) : undefined;
  };
  const patch = (kind: string, resource: Resource, operations: Patch[], dryRun: boolean) => {
    dependencies.run(['-n', namespace, 'patch', kind, resource.metadata.name, '--type=json',
      '--patch-file=/dev/stdin', '-o', 'name', ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify([
      { op: 'test', path: '/metadata/uid', value: resource.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: resource.metadata.resourceVersion }, ...operations,
    ]));
  };
  const save = (state: Resource, value: Snapshot, dryRun: boolean) => {
    if (!state.data) throw new Error('State ConfigMap requires initialized data');
    patch('configmap', state, [
      { op: 'test', path: '/data', value: state.data },
      { op: 'add', path: '/data/window.json', value: JSON.stringify(value) },
    ], dryRun);
    if (!dryRun && !isDeepStrictEqual(load(readState()), value)) throw new Error('State persistence verification failed');
  };
  const checkOwnership = (app: Resource, owner: Resource, revision: string) => {
    if (owner.metadata.ownerReferences?.length) throw new Error('ApplicationSet has another owner');
    if (app.metadata.ownerReferences?.length !== 1 || !app.metadata.ownerReferences.some(reference =>
      reference.uid === owner.metadata.uid && reference.name === maintenanceResources.applicationSet && reference.kind === 'ApplicationSet')) {
      throw new Error('Application ownership mismatch');
    }
    const source = record.parse(app.spec?.source);
    const destination = record.parse(app.spec?.destination);
    const template = record.parse(record.parse(owner.spec?.template).spec);
    if (source.targetRevision !== revision || record.parse(template.source).targetRevision !== revision ||
        source.repoURL !== 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git' ||
        source.path !== 'Infrastructure/helm/korenet-umbrella' ||
        destination.server !== 'https://kubernetes.default.svc' || destination.namespace !== 'korenet') {
      throw new Error('Source or destination mismatch');
    }
  };
  const setSpec = (kind: string, current: Resource, desired: Record<string, unknown>, dryRun: boolean) => {
    patch(kind, current, [{ op: 'test', path: '/spec', value: current.spec }, { op: 'replace', path: '/spec', value: desired }], dryRun);
    if (!dryRun) {
      const verified = read(kind, current.metadata.name);
      if (verified.metadata.uid !== current.metadata.uid || !isDeepStrictEqual(verified.spec, desired)) throw new Error('Policy verification failed');
    }
  };
  const ownedPair = (saved: Snapshot) => {
    const app = read('application', maintenanceResources.application);
    const owner = read('applicationset', maintenanceResources.applicationSet);
    checkOwnership(app, owner, saved.revision);
    if (app.metadata.uid !== saved.applicationUid || owner.metadata.uid !== saved.applicationSetUid ||
        ![saved.applicationSpec, withoutAutomatic(saved.applicationSpec)].some(spec => isDeepStrictEqual(app.spec, spec)) ||
        ![saved.applicationSetSpec, withException(saved.applicationSetSpec)].some(spec => isDeepStrictEqual(owner.spec, spec))) {
      throw new Error('Concurrent policy change');
    }
    return { app, owner };
  };
  const restore = (saved: Snapshot, dryRun: boolean) => {
    let current = ownedPair(saved);
    setSpec('application', current.app, saved.applicationSpec, true);
    setSpec('applicationset', current.owner, saved.applicationSetSpec, true);
    if (dryRun) return;
    if (!isDeepStrictEqual(current.app.spec, saved.applicationSpec)) setSpec('application', current.app, saved.applicationSpec, false);
    current = ownedPair(saved);
    if (!isDeepStrictEqual(current.owner.spec, saved.applicationSetSpec)) setSpec('applicationset', current.owner, saved.applicationSetSpec, false);
    const verified = ownedPair(saved);
    if (!isDeepStrictEqual(verified.app.spec, saved.applicationSpec) || !isDeepStrictEqual(verified.owner.spec, saved.applicationSetSpec)) throw new Error('Restoration incomplete');
    const state = readState();
    const stored = load(state);
    if (!stored || stored.windowId !== saved.windowId || !isDeepStrictEqual(stored, saved)) throw new Error('Recovery record changed');
    save(state, { ...saved, phase: 'RESTORED' }, false);
  };
  try {
    stage = 'state-read';
    const state = readState();
    const existing = load(state);
    if (plan.action === 'RESTORE') {
      if (!existing || existing.windowId !== plan.windowId || existing.revision !== plan.expectedRevision) throw new Error('Recovery binding mismatch');
      snapshot = existing;
      stage = 'restore';
      restore(existing, !plan.execute);
      return { status: 'COMPLETED', exitCode: 0, stdoutTail: summary({ action: plan.action,
        mode: plan.execute ? 'EXECUTE' : 'DRY_RUN', windowId: plan.windowId, restored: plan.execute }), stderrTail: '' };
    }
    if (existing && existing.phase !== 'RESTORED') throw new Error('Maintenance window already exists; restore it first');
    if (existing?.windowId === plan.windowId) throw new Error('Window ID cannot be reused');
    stage = 'owner-preflight';
    const app = read('application', maintenanceResources.application);
    const owner = read('applicationset', maintenanceResources.applicationSet);
    checkOwnership(app, owner, plan.expectedRevision);
    const policy = record.parse(app.spec?.syncPolicy);
    if (!Object.prototype.hasOwnProperty.call(policy, 'automated') || !policy.automated) throw new Error('Application is already paused');
    const desiredOwner = withException(owner.spec!);
    const desiredApp = withoutAutomatic(app.spec!);
    const now = dependencies.now();
    snapshot = {
      version: 1, windowId: plan.windowId, correlationId, revision: plan.expectedRevision,
      startedAt: now.toISOString(), deadline: new Date(now.getTime() + 20 * 60_000).toISOString(), phase: 'PREPARED',
      applicationUid: app.metadata.uid, applicationSetUid: owner.metadata.uid,
      applicationSpec: app.spec!, applicationSetSpec: owner.spec!,
      automatic: field(policy, 'automated'), exceptions: field(owner.spec!, 'ignoreApplicationDifferences'),
    };
    stage = 'server-dry-run';
    save(state, snapshot, true);
    setSpec('applicationset', owner, desiredOwner, true);
    setSpec('application', app, desiredApp, true);
    if (plan.execute) {
      stage = 'persist-before-mutation';
      save(state, snapshot, false);
      stage = 'pause';
      if (dependencies.now().getTime() >= Date.parse(snapshot.deadline)) throw new Error('Deadline reached');
      writesAttempted = true;
      setSpec('applicationset', owner, desiredOwner, false);
      const current = ownedPair(snapshot);
      if (dependencies.now().getTime() >= Date.parse(snapshot.deadline)) throw new Error('Deadline reached');
      setSpec('application', current.app, desiredApp, false);
      const verified = ownedPair(snapshot);
      if (!isDeepStrictEqual(verified.owner.spec, desiredOwner) || !isDeepStrictEqual(verified.app.spec, desiredApp)) throw new Error('Pause not verified');
      const currentState = readState();
      if (!isDeepStrictEqual(load(currentState), snapshot)) throw new Error('Recovery record changed');
      snapshot = { ...snapshot, phase: 'ACTIVE' };
      save(currentState, snapshot, false);
    }
    const observedApp = plan.execute ? read('application', maintenanceResources.application) : app;
    const operation = observedApp.status?.operationState as { phase?: string } | undefined;
    const activeSync = Boolean(observedApp.operation) || ['Running', 'Terminating'].includes(operation?.phase ?? '');
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: summary({ action: plan.action,
      mode: plan.execute ? 'EXECUTE' : 'DRY_RUN', windowId: plan.windowId, deadline: snapshot.deadline,
      automaticSyncPaused: plan.execute, activeSync, repairWindowReady: plan.execute && !activeSync,
      automaticRestoration: false, operatorMustRestoreByDeadline: true }), stderrTail: '' };
  } catch {
    if (writesAttempted && snapshot) {
      try { restore(snapshot, false); return fail('restored'); }
      catch { return fail('restore-required-conflict-or-api-failure'); }
    }
    return fail(snapshot ? 'inspect-persisted-state' : 'no-policy-write-attempted');
  }
}
