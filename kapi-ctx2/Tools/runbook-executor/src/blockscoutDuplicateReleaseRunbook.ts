import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { isAbsolute, join } from 'node:path';
import { z } from 'zod';

export const BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID = 'RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001';
// Closed allowlist of non-Argo Helm releases that duplicate the live explorer; the signed parameters select one.
export const BLOCKSCOUT_DUPLICATE_RELEASES = ['korenet-akskoreneet-korechain-blockscout-backend', 'korenet-akskoreneet-explorer'] as const;
type ReleaseName = typeof BLOCKSCOUT_DUPLICATE_RELEASES[number];
const namespace = 'korenet';
const applicationName = 'korenet-akskoreneet';
const sharedServiceAccount = 'korechain-blockscout';
const liveExplorerDeployments = ['korenet-akskoreneet-korechain-blockscout-backend', 'korenet-akskoreneet-korechain-blockscout-frontend'];

type Target = { kind: string; name: string; resource: string; apiPath: string; helmStorage?: boolean };
const target = (kind: string, name: string, resource: string, apiBase: string, helmStorage = false): Target => ({
  kind, name, resource, apiPath: `${apiBase}/namespaces/${namespace}/${resource.split('.')[0]}/${name}`, helmStorage,
});
// Deletion order: workloads first so nothing mounts the SecretProviderClass, then Helm's release records last.
export const blockscoutDuplicateTargets = (releaseName: ReleaseName): readonly Target[] => [
  target('Deployment', `${releaseName}-frontend`, 'deployments', '/apis/apps/v1'),
  target('Deployment', `${releaseName}-backend`, 'deployments', '/apis/apps/v1'),
  target('Service', `${releaseName}-frontend`, 'services', '/api/v1'),
  target('Service', `${releaseName}-backend`, 'services', '/api/v1'),
  target('SecretProviderClass', `${releaseName}-kv`, 'secretproviderclasses.secrets-store.csi.x-k8s.io', '/apis/secrets-store.csi.x-k8s.io/v1'),
  ...[1, 2, 3].map((version) => target('Secret', `sh.helm.release.v1.${releaseName}.v${version}`, 'secrets', '/api/v1', true)),
];
export const BLOCKSCOUT_DUPLICATE_TARGETS = blockscoutDuplicateTargets(BLOCKSCOUT_DUPLICATE_RELEASES[0]);

const parametersSchema = z.object({
  execute: z.boolean().default(false),
  releaseName: z.enum(BLOCKSCOUT_DUPLICATE_RELEASES).default(BLOCKSCOUT_DUPLICATE_RELEASES[0]),
  executionIntentObject: z.object({
    runbookId: z.literal(BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID),
    requestedAction: z.literal('RETIRE_DUPLICATE_BLOCKSCOUT_HELM_RELEASE'),
    movesMoney: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const objectSchema = z.object({
  kind: z.string(),
  type: z.string().optional(),
  metadata: z.object({
    name: z.string(), namespace: z.literal(namespace), uid: z.string().uuid(), resourceVersion: z.string().min(1),
    annotations: z.record(z.string()).optional(), labels: z.record(z.string()).optional(),
  }).passthrough(),
}).passthrough();
type KubeObject = z.infer<typeof objectSchema>;
const deploymentSchema = objectSchema.extend({ status: z.object({ availableReplicas: z.number().optional() }).passthrough().optional() });
const applicationSchema = z.object({
  spec: z.object({ destination: z.object({ server: z.literal('https://kubernetes.default.svc'), namespace: z.literal(namespace) }) }).passthrough(),
  status: z.object({ resources: z.array(z.object({ kind: z.string(), name: z.string(), namespace: z.string().optional() }).passthrough()) }).passthrough(),
}).passthrough();
const listSchema = z.object({ items: z.array(z.record(z.unknown())) });
type Result = { status: string; exitCode: number; stdoutTail: string; stderrTail: string };

const argoTracked = (object: KubeObject): boolean => Boolean(object.metadata.annotations?.['argocd.argoproj.io/tracking-id']);

export function dispatchBlockscoutDuplicateReleaseRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>,
): Result {
  const parsed = parametersSchema.safeParse(parameters);
  const releaseName = parsed.success ? parsed.data.releaseName : BLOCKSCOUT_DUPLICATE_RELEASES[0];
  const targets = blockscoutDuplicateTargets(releaseName);
  const summary = { correlationId, runbookId, context: 'akskoreneet', namespace, release: releaseName };
  const fail = (reason: string): Result => ({ status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary), stderrTail: reason });
  if (!parsed.success || runbookId !== BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success) {
    return fail('Invalid duplicate Blockscout release request');
  }
  if (parsed.data.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return fail('Confirmation mismatch');

  const run = (args: string[], input?: string): string => {
    const result = spawnSync('kubectl', ['--context', 'akskoreneet', ...args], {
      encoding: 'utf8', input, timeout: 120_000, maxBuffer: 16 * 1024 * 1024,
    });
    if (result.error || result.status !== 0) throw new Error('Kubernetes request failed');
    return String(result.stdout ?? '').trim();
  };
  const read = (ns: string, resource: string, name: string): KubeObject | null => {
    const raw = run(['-n', ns, 'get', resource, name, '--ignore-not-found=true', '-o', 'json']);
    return raw ? objectSchema.parse(JSON.parse(raw)) : null;
  };
  // Every target must belong to this Helm release and never to Argo, so the shared ServiceAccount
  // and the live explorer can never be selected even if names drift.
  const checkTarget = (spec: Target, object: KubeObject | null): void => {
    if (!object) return;
    if (object.kind !== spec.kind || object.metadata.name !== spec.name || argoTracked(object)) throw new Error(`Unexpected ${spec.kind}/${spec.name}`);
    if (spec.helmStorage) {
      const labels = object.metadata.labels ?? {};
      if (object.type !== 'helm.sh/release.v1' || labels.owner !== 'helm' || labels.name !== releaseName) throw new Error(`Not a release record: ${spec.name}`);
    } else if (object.metadata.annotations?.['meta.helm.sh/release-name'] !== releaseName) {
      throw new Error(`${spec.kind}/${spec.name} is not owned by ${releaseName}`);
    }
  };
  const checkLiveExplorer = (): void => {
    for (const name of liveExplorerDeployments) {
      const raw = run(['-n', namespace, 'get', 'deployment', name, '-o', 'json']);
      const deployment = deploymentSchema.parse(JSON.parse(raw));
      if (!argoTracked(deployment) || deployment.metadata.annotations?.['meta.helm.sh/release-name'] || (deployment.status?.availableReplicas ?? 0) < 1) {
        throw new Error(`Live explorer deployment ${name} is not an available Argo workload`);
      }
    }
    const account = read(namespace, 'serviceaccount', sharedServiceAccount);
    if (!account || !argoTracked(account)) throw new Error('Shared ServiceAccount is missing or not Argo-owned');
  };
  const checkNotRouted = (): void => {
    const duplicates = new Set(targets.filter((spec) => spec.kind === 'Service').map((spec) => spec.name));
    for (const ns of [namespace, 'default']) {
      const ingresses = listSchema.parse(JSON.parse(run(['-n', ns, 'get', 'ingresses', '-o', 'json']))).items;
      if (JSON.stringify(ingresses).match(new RegExp(`"name":"(${[...duplicates].join('|')})"`))) throw new Error(`An ingress in ${ns} routes to the duplicate release`);
      const services = listSchema.parse(JSON.parse(run(['-n', ns, 'get', 'services', '-o', 'json']))).items;
      if (services.some((service) => [...duplicates].some((name) => String((service.spec as { externalName?: string } | undefined)?.externalName ?? '').startsWith(`${name}.`)))) {
        throw new Error(`An ExternalName service in ${ns} points at the duplicate release`);
      }
    }
  };
  const checkNotArgoManaged = (): void => {
    const application = applicationSchema.parse(JSON.parse(run(['-n', 'argocd', 'get', 'applications.argoproj.io', applicationName, '-o', 'json'])));
    const managed = new Set(application.status.resources.filter((resource) => resource.namespace === namespace).map((resource) => `${resource.kind}/${resource.name}`));
    if (targets.some((spec) => managed.has(`${spec.kind}/${spec.name}`))) throw new Error('Argo manages a duplicate target');
  };
  const deleteOptions = (object: KubeObject, dryRun: boolean): string => JSON.stringify({
    apiVersion: 'v1', kind: 'DeleteOptions', propagationPolicy: 'Background',
    preconditions: { uid: object.metadata.uid, resourceVersion: object.metadata.resourceVersion },
    ...(dryRun ? { dryRun: ['All'] } : {}),
  });
  // Release records hold rendered chart values; evidence keeps only their identity, never .data.
  const evidenceOf = (spec: Target, object: KubeObject): unknown => (spec.helmStorage
    ? { kind: object.kind, type: object.type, metadata: object.metadata }
    : object);

  let attempted = false;
  try {
    checkLiveExplorer();
    checkNotRouted();
    checkNotArgoManaged();
    const originals = targets.map((spec) => ({ spec, object: read(namespace, spec.resource, spec.name) }));
    originals.forEach(({ spec, object }) => checkTarget(spec, object));
    const present = originals.filter((entry): entry is { spec: Target; object: KubeObject } => entry.object !== null);
    if (present.length === 0) {
      return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'NO_CHANGE', deleted: [] }), stderrTail: '' };
    }
    present.forEach(({ spec, object }) => run(['delete', '--raw', spec.apiPath, '-f', '-'], deleteOptions(object, true)));
    const plan = present.map(({ spec }) => `${spec.kind}/${spec.name}`);
    if (!parsed.data.execute) {
      return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'DRY_RUN', wouldDelete: plan }), stderrTail: '' };
    }
    const directory = process.env.KORENET_SOVEREIGN_EVIDENCE_DIR;
    if (!directory || !isAbsolute(directory)) return fail('Absolute KORENET_SOVEREIGN_EVIDENCE_DIR is required before deletion');
    const evidenceDirectory = join(directory, runbookId);
    mkdirSync(evidenceDirectory, { recursive: true });
    const evidencePath = join(evidenceDirectory, `${correlationId}.json`);
    writeFileSync(evidencePath, JSON.stringify({
      ...summary, timestampUtc: new Date().toISOString(), originals: present.map(({ spec, object }) => evidenceOf(spec, object)),
    }, null, 2), { flag: 'wx', mode: 0o600 });

    checkLiveExplorer();
    checkNotRouted();
    checkNotArgoManaged();
    for (const { spec, object } of present) {
      const current = read(namespace, spec.resource, spec.name);
      if (!current || current.metadata.uid !== object.metadata.uid || current.metadata.resourceVersion !== object.metadata.resourceVersion) {
        throw new Error(`${spec.kind}/${spec.name} changed during preflight`);
      }
    }
    attempted = true;
    for (const { spec, object } of present) run(['delete', '--raw', spec.apiPath, '-f', '-'], deleteOptions(object, false));
    const remaining = present.filter(({ spec, object }) => read(namespace, spec.resource, spec.name)?.metadata.uid === object.metadata.uid);
    if (remaining.length > 0) throw new Error('Deletion not verified');
    checkLiveExplorer();
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'EXECUTE', deleted: plan, evidencePath }), stderrTail: '' };
  } catch {
    return fail(attempted
      ? 'Deletion attempted but completion unverified; inspect live state before retrying'
      : 'Preflight or evidence persistence failed; no live deletion attempted');
  }
}
