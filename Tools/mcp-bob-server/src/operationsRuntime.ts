import { execFile } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { z } from 'zod';
import { argoControllers, canonicalHash } from './argoOperations';

export async function runReadOnlyKubectl(args: string[]): Promise<string> {
  if (args[0] !== 'get' || args.some(argument => /[\r\n]/.test(argument))) throw new Error('Only fixed read-only discovery is supported');
  let connection = ['--context', 'akskoreneet'];
  if (process.env['KUBERNETES_SERVICE_HOST']) {
    const namespace = (await readFile('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8')).trim();
    if (namespace !== 'korenet-copilot') throw new Error('Unexpected in-cluster namespace');
    connection = ['--kubeconfig=/dev/null'];
  }
  return new Promise((resolve, reject) => {
    execFile('kubectl', [...connection, '--request-timeout=20s', ...args], { timeout: 25000, maxBuffer: 8 * 1024 * 1024, windowsHide: true }, (error, stdout) => {
      if (error) reject(new Error('Kubernetes discovery failed; no user cancellation inferred'));
      else resolve(stdout);
    });
  });
}

const argoObject = z.object({
  metadata: z.object({ name: z.string(), namespace: z.literal('argocd'), uid: z.string().uuid(), ownerReferences: z.array(z.object({ kind: z.string(), name: z.string() })).optional() }),
  spec: z.record(z.unknown()), operation: z.unknown().optional(),
  status: z.object({ operationState: z.object({ phase: z.string() }).optional() }).passthrough().optional(),
});
export async function getArgoStatus(run = runReadOnlyKubectl) {
  const documents = await Promise.all(argoControllers.map(async target => argoObject.parse(JSON.parse(await run(['get', target.kind, target.name, '-n', 'argocd', '-o', 'json'])))));
  const controllers = documents.map((document, index) => {
    if (document.metadata.name !== argoControllers[index]!.name) throw new Error('Controller identity mismatch');
    const { replicas, ...spec } = document.spec;
    return { ...argoControllers[index], uid: document.metadata.uid, replicas: z.number().int().nonnegative().parse(replicas), specSha256: canonicalHash(spec) };
  });
  const readObjects = async (kind: string) => z.object({ items: z.array(argoObject) }).parse(JSON.parse(await run(['get', kind, '-n', 'argocd', '-o', 'json']))).items;
  const applications = await readObjects('applications.argoproj.io');
  const applicationSets = await readObjects('applicationsets.argoproj.io');
  const normalize = (items: typeof applications) => items.map(item => ({ name: item.metadata.name, uid: item.metadata.uid, specSha256: canonicalHash(item.spec) })).sort((left, right) => left.name.localeCompare(right.name));
  const snapshot = { controllers, applications: normalize(applications), applicationSets: normalize(applicationSets) };
  return {
    snapshot, snapshotSha256: canonicalHash(snapshot),
    activeApplications: applications.filter(item => item.operation || ['Running', 'Terminating'].includes(item.status?.operationState?.phase ?? '')).map(item => item.metadata.name),
    applications: applications.map(item => ({ name: item.metadata.name, owners: item.metadata.ownerReferences ?? [], source: item.spec.source, sources: item.spec.sources, destination: item.spec.destination })),
    applicationSets: applicationSets.map(item => ({ name: item.metadata.name, specSha256: canonicalHash(item.spec) })),
    observedAt: new Date().toISOString(), readOnly: true,
  };
}

export const promotionRunbookId = 'RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001';
export const promotionParametersSchema = z.object({
  execute: z.boolean(), targetRevision: z.string().regex(/^[a-f0-9]{40}$/), rollbackRevision: z.string().regex(/^[a-f0-9]{40}$/),
  preExistingUnavailableDeployments: z.array(z.string().regex(/^[a-z0-9][a-z0-9.-]*$/)).max(5000),
  timeoutSeconds: z.number().int().min(300).max(1800),
  executionIntentObject: z.object({ runbookId: z.literal(promotionRunbookId), requestedAction: z.literal('RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA'),
    movesMoney: z.literal(false), financialExecution: z.literal(false), verificationOnly: z.literal(false) }).strict(),
}).strict();

export async function resolveLatestMain(fetcher: typeof fetch = fetch): Promise<string> {
  const tokenFile = process.env['BOB_GITHUB_TOKEN_FILE']?.trim();
  if (!tokenFile) throw new Error('BOB_GITHUB_TOKEN_FILE is required for private repository discovery');
  let token: string;
  try {
    token = (await readFile(tokenFile, 'utf8')).trim();
  } catch {
    throw new Error('GitHub discovery credential file is unreadable; verify the mounted credential');
  }
  if (!token || /[\r\n]/.test(token)) throw new Error('GitHub discovery credential file is empty or malformed');
  const headers: Record<string, string> = { Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' };
  headers.Authorization = `Bearer ${token}`;
  const response = await fetcher('https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/commits/main', {
    headers, signal: AbortSignal.timeout(20000), redirect: 'error',
  });
  if (!response.ok) {
    const detail = [401, 403, 404].includes(response.status)
      ? '; verify repository access for the configured service credential; a 404 does not establish that main is absent'
      : '';
    throw new Error(`Latest version discovery returned HTTP ${response.status}${detail}`);
  }
  return z.object({ sha: z.string().regex(/^[a-f0-9]{40}$/) }).parse(await response.json()).sha;
}

export async function prepareFleetPromotion(correlationId: string, run = runReadOnlyKubectl, resolve = resolveLatestMain) {
  z.string().uuid().parse(correlationId);
  const argo = await getArgoStatus(run);
  const targetRevision = await resolve();
  const list = z.object({ items: z.array(z.object({
    kind: z.string(), metadata: z.object({ name: z.string(), namespace: z.string(), labels: z.record(z.string()).optional() }),
    spec: z.object({ replicas: z.number().optional(), template: z.object({ spec: z.object({ containers: z.array(z.object({ name: z.string(), image: z.string() })) }) }) }),
    status: z.object({ availableReplicas: z.number().optional(), numberAvailable: z.number().optional(), desiredNumberScheduled: z.number().optional() }).optional(),
  })) }).parse(JSON.parse(await run(['get', 'deployments,statefulsets,daemonsets', '-A', '-o', 'json'])));
  const workloads = list.items.map(item => ({
    kind: item.kind, namespace: item.metadata.namespace, name: item.metadata.name,
    application: item.metadata.labels?.['argocd.argoproj.io/instance'] ?? null,
    helmRelease: item.metadata.labels?.['app.kubernetes.io/instance'] ?? null,
    images: item.spec.template.spec.containers,
  }));
  const baseline = list.items.filter(item => item.kind === 'Deployment' && item.metadata.namespace === 'korenet' && (item.spec.replicas ?? 1) > (item.status?.availableReplicas ?? 0)).map(item => item.metadata.name).sort();
  const umbrella = argo.applications.find(item => item.name === 'korenet-akskoreneet');
  const source = z.object({ repoURL: z.literal('https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'), path: z.literal('Infrastructure/helm/korenet-umbrella'), targetRevision: z.string().regex(/^[a-f0-9]{40}$/) }).safeParse(umbrella?.source);
  const destination = z.object({ server: z.literal('https://kubernetes.default.svc'), namespace: z.literal('korenet') }).safeParse(umbrella?.destination);
  const supported = !!umbrella && !umbrella.sources && source.success && destination.success && umbrella.owners.some(owner => owner.kind === 'ApplicationSet' && owner.name === 'korenet-umbrella-multicluster');
  const parameters = supported && source.success && argo.activeApplications.length === 0 ? promotionParametersSchema.parse({
    execute: true, targetRevision, rollbackRevision: source.data.targetRevision,
    preExistingUnavailableDeployments: baseline, timeoutSeconds: 600,
    executionIntentObject: { runbookId: promotionRunbookId, requestedAction: 'RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA', movesMoney: false, financialExecution: false, verificationOnly: false },
  }) : null;
  const applicationsWithoutAdapter = argo.applications.filter(item => item.name !== 'korenet-akskoreneet' || !supported).map(item => item.name);
  const workloadsWithoutVerifiedOwner = workloads.filter(item => item.application !== 'korenet-akskoreneet');
  return {
    status: 'PROPOSED', executed: false, correlationId, observedAt: argo.observedAt,
    scope: 'Discovered workloads on akskoreneet; other clusters require separate discovery',
    targetRevision, latestResolvedFrom: 'Kore-Collective-Pty-Ltd/KoreNet main',
    imagesPromotedIndependently: false, imagePolicy: 'Use image versions declared by the pinned Git revision; never substitute floating latest tags',
    fullFleetCoverageVerified: false, applicationsWithoutAdapter, workloadsWithoutVerifiedOwner,
    blockers: [...argo.activeApplications.map(name => `Active sync: ${name}`), ...(!supported ? ['Umbrella ownership or source does not match the registered release handler'] : [])],
    workloads, argoSnapshotSha256: argo.snapshotSha256,
    handoff: parameters ? { runbookId: promotionRunbookId, parameters, correlationId,
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${promotionRunbookId}`, executionTool: 'runbooks_execute', approvalEnvelopeRequired: true, pnrPreflightRequired: true } : null,
  };
}