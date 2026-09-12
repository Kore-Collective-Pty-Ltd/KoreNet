import { createHash } from 'node:crypto';
import { execFile } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { mkdir, open, readFile, unlink, rmdir } from 'node:fs/promises';
import { isAbsolute, join } from 'node:path';
import { z } from 'zod';

export type ArgoControlResult = { status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string };

export const ARGO_RECONCILIATION_RUNBOOK_ID = 'RB-ARGO-RECONCILIATION-CONTROL-001';
const targets = [
  { kind: 'deployment', name: 'argocd-applicationset-controller' },
  { kind: 'statefulset', name: 'argocd-application-controller' },
] as const;
const hashSchema = z.string().regex(/^[a-f0-9]{64}$/);
const parametersSchema = z.object({
  execute: z.boolean().default(false), action: z.enum(['SUSPEND', 'RESTORE']),
  expectedSnapshotSha256: hashSchema, suspensionId: z.string().uuid().optional(),
  maintenanceMinutes: z.number().int().min(5).max(30).default(15),
  supervisedRestorationAcknowledged: z.literal(true),
  executionIntentObject: z.object({
    runbookId: z.literal(ARGO_RECONCILIATION_RUNBOOK_ID),
    requestedAction: z.enum(['SUSPEND_ARGO_RECONCILIATION', 'RESTORE_ARGO_RECONCILIATION']),
    movesMoney: z.literal(false), financialExecution: z.literal(false), verificationOnly: z.literal(false),
  }).strict(),
}).strict().superRefine((value, context) => {
  if ((value.action === 'RESTORE') !== !!value.suspensionId ||
      value.executionIntentObject.requestedAction !== `${value.action}_ARGO_RECONCILIATION`) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: 'Action, intent and suspension ID must agree' });
  }
});
const objectSchema = z.object({
  metadata: z.object({ name: z.string(), namespace: z.literal('argocd'), uid: z.string().uuid(), resourceVersion: z.string().min(1) }),
  spec: z.record(z.unknown()), operation: z.unknown().optional(),
  status: z.object({ operationState: z.object({ phase: z.string() }).optional() }).passthrough().optional(),
});
type KubeObject = z.infer<typeof objectSchema>;
const controllerSchema = z.object({ kind: z.enum(['deployment', 'statefulset']), name: z.string(), uid: z.string().uuid(),
  replicas: z.number().int().nonnegative(), specSha256: hashSchema });
const recordSchema = z.object({ suspensionId: z.string().uuid(), controllers: z.array(controllerSchema).length(2),
  startedAt: z.string().datetime(), deadline: z.string().datetime(),
}).strict();
type Suspension = z.infer<typeof recordSchema>;

export function argoHash(value: unknown): string {
  const normalize = (item: unknown): unknown => Array.isArray(item) ? item.map(normalize)
    : item !== null && typeof item === 'object'
      ? Object.fromEntries(Object.entries(item).sort(([left], [right]) => left.localeCompare(right)).map(([key, entry]) => [key, normalize(entry)]))
      : item;
  return createHash('sha256').update(JSON.stringify(normalize(value))).digest('hex');
}

export type ArgoDependencies = {
  now?: () => Date;
  run: (args: string[], input?: string) => Promise<string>;
  load: () => Promise<Suspension | null>;
  save: (record: Suspension) => Promise<void>;
  clear: () => Promise<void>;
  lock: () => Promise<() => Promise<void>>;
};

export function argoConnectionArgs(
  environment: NodeJS.ProcessEnv = process.env,
  readNamespace: () => string = () => readFileSync('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8'),
): string[] {
  if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT']) return ['--context', 'akskoreneet'];
  if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] || readNamespace().trim() !== 'korenet-copilot') {
    throw new Error('Invalid Argo executor pod environment');
  }
  return ['--kubeconfig=/dev/null'];
}

export const runArgoKubectl: ArgoDependencies['run'] = (args, input) => new Promise((resolve, reject) => {
  const child = execFile('kubectl', [...argoConnectionArgs(), '--request-timeout=30s', ...args], {
    encoding: 'utf8', timeout: 150_000, maxBuffer: 4 * 1024 * 1024, killSignal: 'SIGKILL',
  }, (error, stdout) => {
    if (error) reject(new Error('Argo Kubernetes command failed or timed out'));
    else resolve(stdout);
  });
  child.stdin?.on('error', () => {
    child.kill('SIGKILL');
    reject(new Error('Argo Kubernetes command input failed'));
  });
  child.stdin?.end(input);
});
function evidenceRoot(): string {
  const root = process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'];
  if (!root || !isAbsolute(root)) throw new Error('Durable evidence storage is required');
  return join(root, ARGO_RECONCILIATION_RUNBOOK_ID);
}
async function saveExclusive(file: string, record: Suspension) {
  const descriptor = await open(file, 'wx', 0o600);
  try { await descriptor.writeFile(JSON.stringify(record)); await descriptor.sync(); }
  finally { await descriptor.close(); }
}
const defaults: ArgoDependencies = {
  run: runArgoKubectl,
  load: async () => {
    try { return recordSchema.parse(JSON.parse(await readFile(join(evidenceRoot(), 'active.json'), 'utf8'))); }
    catch (error) { if ((error as NodeJS.ErrnoException).code === 'ENOENT') return null; throw error; }
  },
  save: async record => {
    await saveExclusive(join(evidenceRoot(), `${record.suspensionId}.json`), record);
    await saveExclusive(join(evidenceRoot(), 'active.json'), record);
  },
  clear: async () => unlink(join(evidenceRoot(), 'active.json')),
  lock: async () => {
    const directory = evidenceRoot();
    await mkdir(directory, { recursive: true, mode: 0o700 });
    const lockPath = join(directory, 'operation.lock');
    await mkdir(lockPath, { mode: 0o700 });
    return () => rmdir(lockPath);
  },
};

export async function readArgoSnapshot(run: ArgoDependencies['run']) {
  const read = async (kind: string, name?: string) => JSON.parse(await run(['-n', 'argocd', 'get', kind, ...(name ? [name] : []), '-o', 'json'])) as unknown;
  const documents = await Promise.all(targets.map(async target => {
    const document = objectSchema.parse(await read(target.kind, target.name));
    if (document.metadata.name !== target.name) throw new Error('Controller identity mismatch');
    return document;
  }));
  const controllers = documents.map((document, index) => {
    const { replicas, ...spec } = document.spec;
    return controllerSchema.parse({ ...targets[index], uid: document.metadata.uid, replicas, specSha256: argoHash(spec) });
  });
  const applications = z.object({ items: z.array(objectSchema) }).parse(await read('applications.argoproj.io')).items;
  const applicationSets = z.object({ items: z.array(objectSchema) }).parse(await read('applicationsets.argoproj.io')).items;
  const mapObjects = (items: KubeObject[]) => items.map(item => ({ name: item.metadata.name, uid: item.metadata.uid, specSha256: argoHash(item.spec) })).sort((left, right) => left.name.localeCompare(right.name));
  const snapshot = { controllers, applications: mapObjects(applications), applicationSets: mapObjects(applicationSets) };
  const activeApplications = applications.filter(item => item.operation || ['Running', 'Terminating'].includes(item.status?.operationState?.phase ?? '')).map(item => item.metadata.name);
  return { snapshot, snapshotSha256: argoHash(snapshot), activeApplications, documents };
}

export async function dispatchArgoReconciliationRunbook(correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, dependencies: ArgoDependencies = defaults): Promise<ArgoControlResult> {
  let stage = 'validation';
  let release: (() => Promise<void>) | undefined;
  let result: ArgoControlResult;
  let suspensionId: string | undefined;
  let deadline: string | undefined;
  const now = dependencies.now ?? (() => new Date());
  const output = (success: boolean, details: Record<string, unknown>): ArgoControlResult => ({
    status: success ? 'COMPLETED' : 'FAILED', exitCode: success ? 0 : 1,
    stdoutTail: JSON.stringify({ correlationId, causationId: correlationId, timestampUtc: now().toISOString(),
      eventType: 'argo.reconciliation.control', runbookId, stage, suspensionId, deadline,
      maintenanceExpired: deadline ? now().getTime() >= Date.parse(deadline) : false, ...details }),
    stderrTail: success ? '' : `Argo reconciliation operation failed at ${stage}; inspect suspension evidence before recovery.`,
  });
  try {
    z.string().uuid().parse(correlationId);
    if (runbookId !== ARGO_RECONCILIATION_RUNBOOK_ID) throw new Error('Runbook mismatch');
    const plan = parametersSchema.parse(parameters);
    if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) throw new Error('Confirmation required');
    stage = 'durable-lock';
    release = await dependencies.lock();
    stage = 'snapshot';
    const current = await readArgoSnapshot(dependencies.run);
    if (current.snapshotSha256 !== plan.expectedSnapshotSha256) throw new Error('Snapshot changed');
    if (plan.action === 'SUSPEND' && current.activeApplications.length) throw new Error('Application sync active');
    const hpas = z.object({ items: z.array(z.object({ spec: z.object({ scaleTargetRef: z.object({ name: z.string() }) }) })) })
      .parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', 'hpa', '-o', 'json'])));
    if (hpas.items.some(item => targets.some(target => target.name === item.spec.scaleTargetRef.name))) throw new Error('Controller is autoscaled');
    const saved = await dependencies.load();
    let record: Suspension;
    if (plan.action === 'SUSPEND') {
      if (saved || current.snapshot.controllers.some(controller => controller.replicas < 1)) throw new Error('Existing suspension or stopped controller');
      const startedAt = now();
      record = { suspensionId: correlationId, controllers: current.snapshot.controllers,
        startedAt: startedAt.toISOString(), deadline: new Date(startedAt.getTime() + plan.maintenanceMinutes * 60_000).toISOString() };
    } else {
      if (!saved || saved.suspensionId !== plan.suspensionId) throw new Error('Suspension not active');
      record = recordSchema.parse(saved);
      record.controllers.forEach((original, index) => {
        const live = current.snapshot.controllers[index]!;
        if (original.kind !== targets[index]!.kind || original.name !== targets[index]!.name || original.replicas < 1 ||
            live.uid !== original.uid || live.specSha256 !== original.specSha256 || ![0, original.replicas].includes(live.replicas)) {
          throw new Error('Controller changed since suspension');
        }
      });
    }
    suspensionId = record.suspensionId;
    deadline = record.deadline;
    const patch = async (index: number, dryRun: boolean) => {
      const target = targets[index]!;
      const document = objectSchema.parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', target.kind, target.name, '-o', 'json'])));
      const { replicas, ...spec } = document.spec;
      const original = record.controllers[index]!;
      if (document.metadata.uid !== original.uid || argoHash(spec) !== original.specSha256 || ![0, original.replicas].includes(Number(replicas))) throw new Error('Concurrent controller change');
      const desired = plan.action === 'SUSPEND' ? 0 : original.replicas;
      await dependencies.run(['-n', 'argocd', 'patch', target.kind, target.name, '--type=json', '--patch-file=/dev/stdin', '-o', 'name', ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify([
        { op: 'test', path: '/metadata/uid', value: original.uid },
        { op: 'test', path: '/metadata/resourceVersion', value: document.metadata.resourceVersion },
        { op: 'test', path: '/spec', value: document.spec },
        { op: 'replace', path: '/spec/replicas', value: desired },
      ]));
    };
    stage = 'server-dry-run';
    for (let index = 0; index < targets.length; index++) await patch(index, true);
    if (!plan.execute) {
      result = output(true, { dryRun: true, snapshot: current.snapshot, snapshotSha256: current.snapshotSha256 });
    } else {
    stage = 'persist-suspension';
    if (plan.action === 'SUSPEND') await dependencies.save(record);
    for (let index = 0; index < targets.length; index++) {
      stage = `scale-${targets[index]!.name}`;
      if (plan.action === 'SUSPEND') {
        if (now().getTime() >= Date.parse(record.deadline)) throw new Error('Maintenance deadline elapsed');
        const check = await readArgoSnapshot(dependencies.run);
        if (check.activeApplications.length || argoHash(check.snapshot.applications) !== argoHash(current.snapshot.applications) ||
            argoHash(check.snapshot.applicationSets) !== argoHash(current.snapshot.applicationSets)) throw new Error('Argo changed during suspension');
      }
      await patch(index, false);
      if (plan.action === 'SUSPEND') {
        const selector = z.object({ matchLabels: z.record(z.string()), matchExpressions: z.array(z.unknown()).max(0).optional() })
          .parse(current.documents[index]!.spec.selector);
        const labels = Object.entries(selector.matchLabels).map(([key, value]) => `${key}=${value}`).join(',');
        if (!labels) throw new Error('Empty controller selector');
        await dependencies.run(['-n', 'argocd', 'wait', '--for=delete', 'pod', '-l', labels, '--timeout=120s']);
      } else {
        await dependencies.run(['-n', 'argocd', 'rollout', 'status', `${targets[index]!.kind}/${targets[index]!.name}`, '--timeout=120s']);
      }
    }
    stage = 'verify';
    const final = await readArgoSnapshot(dependencies.run);
    final.snapshot.controllers.forEach((controller, index) => {
      const original = record.controllers[index]!;
      if (controller.uid !== original.uid || controller.specSha256 !== original.specSha256 || controller.replicas !== (plan.action === 'SUSPEND' ? 0 : original.replicas)) throw new Error('Final controller mismatch');
    });
    if (plan.action === 'SUSPEND') {
      for (const target of targets) {
        const document = z.object({
          metadata: z.object({ generation: z.number().int().positive() }),
          spec: z.object({ selector: z.object({ matchLabels: z.record(z.string()) }) }),
          status: z.object({ observedGeneration: z.number().int(), replicas: z.number().optional(), readyReplicas: z.number().optional() }),
        }).parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', target.kind, target.name, '-o', 'json'])));
        if (document.status.observedGeneration !== document.metadata.generation ||
            (document.status.replicas ?? 0) !== 0 || (document.status.readyReplicas ?? 0) !== 0) throw new Error('Controller has not stopped');
        const labels = Object.entries(document.spec.selector.matchLabels).map(([key, value]) => `${key}=${value}`).join(',');
        if (!labels) throw new Error('Empty controller selector');
        z.object({ items: z.array(z.unknown()).length(0) }).parse(JSON.parse(
          await dependencies.run(['-n', 'argocd', 'get', 'pods', '-l', labels, '-o', 'json']),
        ));
      }
    }
    if (plan.action === 'SUSPEND' && (final.activeApplications.length || argoHash(final.snapshot.applications) !== argoHash(current.snapshot.applications) || argoHash(final.snapshot.applicationSets) !== argoHash(current.snapshot.applicationSets))) throw new Error('Argo changed during final verification');
    if (plan.action === 'SUSPEND' && now().getTime() >= Date.parse(record.deadline)) throw new Error('Maintenance deadline elapsed');
    if (plan.action === 'RESTORE') {
      for (let index = 0; index < targets.length; index++) {
        const target = targets[index]!;
        const document = z.object({
          metadata: z.object({ generation: z.number().int().positive() }),
          status: z.object({ observedGeneration: z.number().int(), replicas: z.number().int(), readyReplicas: z.number().int(), availableReplicas: z.number().optional(), updatedReplicas: z.number().optional(), currentRevision: z.string().optional(), updateRevision: z.string().optional() }),
        }).parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', target.kind, target.name, '-o', 'json'])));
        const desired = record.controllers[index]!.replicas;
        if (document.status.observedGeneration !== document.metadata.generation || document.status.replicas !== desired || document.status.readyReplicas !== desired) throw new Error('Controller restoration not healthy');
        if (target.kind === 'deployment' && (document.status.availableReplicas !== desired || document.status.updatedReplicas !== desired)) throw new Error('Deployment restoration incomplete');
        if (target.kind === 'statefulset' && (!document.status.currentRevision || document.status.currentRevision !== document.status.updateRevision)) throw new Error('StatefulSet restoration incomplete');
      }
      await dependencies.clear();
    }
    result = output(true, { action: plan.action, snapshot: final.snapshot, snapshotSha256: final.snapshotSha256, workloadsDeleted: false });
    }
  } catch {
    result = output(false, { automaticRestartAttempted: false, recovery: 'Inspect active suspension and use a separately approved RESTORE; do not blindly replay.' });
  } finally {
    if (release) {
      try { await release(); }
      catch { result = output(false, { lockRecoveryRequired: true }); }
    }
  }
  return result!;
}