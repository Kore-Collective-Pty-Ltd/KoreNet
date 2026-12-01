import { spawn } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { z } from 'zod';
import {
  EIB_DEPLOYMENT_NAME, EIB_DEPLOYMENT_PROPOSAL_ID,
  EibDeploymentInputs, prepareEibDeploymentProposal,
} from './eibDeploymentProposal';
import {
  EibSecretProviderClassMetadata, EibServiceAccountMetadata, validateEibDeploymentPreflight,
} from './eibDeploymentPreflight';

const hash = z.string().regex(/^[a-f0-9]{64}$/);
const name = z.string().max(63).regex(/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/);
const image = z.string().regex(/^korenetsacr\.azurecr\.io\/emirates-islamic-bank-module@sha256:[a-f0-9]{64}$/);
const reference = z.object({ name, key: z.string().min(1).max(253).regex(/^[A-Za-z0-9._-]+$/) }).strict();
const references = z.object({
  EIB_FLEXCUBE_ENDPOINT: reference, EIB_FLEXCUBE_API_KEY: reference,
  EIB_PAYMENT_ENDPOINT: reference, EIB_PAYMENT_API_KEY: reference,
  EIB_WEBHOOK_SECRET: reference, JWT__SecretKey: reference, ConnectionStrings__Redis: reference,
}).strict();

export const eibIntegrationRolloutInputSchema = z.object({
  correlationId: z.string().uuid(), image, serviceAccount: name, secretProviderClass: name,
  serviceBusNamespace: z.string().max(253)
    .regex(/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.servicebus\.windows\.net$/),
  credentialReferences: references,
  executionIntentObject: z.object({
    runbookId: z.literal(EIB_DEPLOYMENT_PROPOSAL_ID), movesMoney: z.literal(false),
    requestedAction: z.literal('DEPLOY_ISOLATED_EIB_SERVICE'),
  }).strict(),
  manifestSha256: hash, expectedClusterUid: z.string().uuid(),
  provenance: z.object({ image, sourceSnapshotSha256: hash, reviewReceiptSha256: hash }).strict(),
  execute: z.boolean().default(false),
}).strict().superRefine((input, context) => {
  if (input.provenance.image !== input.image) {
    context.addIssue({ code: z.ZodIssueCode.custom, path: ['provenance', 'image'], message: 'Image binding mismatch' });
  }
});

export type EibIntegrationRolloutInput = z.infer<typeof eibIntegrationRolloutInputSchema>;
export type EibKubectlResult = Readonly<{
  exitCode: number | null; stdout: string; stderr?: string; outcomeUnknown?: boolean;
}>;
export type EibKubectlRunner = (
  args: readonly string[], options: Readonly<{ stdin?: string; timeoutMs: number; maxBuffer: number }>,
) => Promise<EibKubectlResult>;
export type EibIntegrationRolloutDependencies = Readonly<{
  kubectl?: EibKubectlRunner;
  beforeCommit?: (context: Readonly<{
    correlationId: string; runbookId: typeof EIB_DEPLOYMENT_PROPOSAL_ID;
    phase: 'SERVER_DRY_RUN' | 'CREATE' | 'CLEANUP'; resource?: 'Deployment' | 'Service';
  }>) => Promise<boolean>;
}>;
export type EibIntegrationRolloutStatus = 'REJECTED' | 'METADATA_VERIFIED_NO_EXECUTION'
  | 'COMPLETED' | 'FAILED' | 'FAILED_CLEANED_UP' | 'OUTCOME_UNKNOWN'
  | 'PARTIAL_FAILURE_REQUIRES_RECONCILIATION';
type Kind = 'Deployment' | 'Service';
type Created = { kind: Kind; uid: string };
export type EibIntegrationRolloutResult = Readonly<{
  status: EibIntegrationRolloutStatus; code: string; correlationId: string; causationId: string;
  timestampUtc: string; eventType: 'eib.rollout.result'; runbookId: typeof EIB_DEPLOYMENT_PROPOSAL_ID;
  movesMoney: false; secretValuesRead: false; bankAuthenticationVerified: false;
  provenanceExternallyVerified: false; provenanceBinding: 'OPERATOR_BOUND_CLAIMS_ONLY';
  executionAttempted: boolean; created: readonly Created[]; cleanedUp: readonly Created[];
  cleanupCode?: string;
}>;

export function canonicalEibJson(value: unknown): string {
  if (value === null || typeof value === 'string' || typeof value === 'boolean'
    || (typeof value === 'number' && Number.isFinite(value))) return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalEibJson).join(',')}]`;
  if (typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype) {
    return `{${Object.keys(value).sort().map((key) =>
      `${JSON.stringify(key)}:${canonicalEibJson((value as Record<string, unknown>)[key])}`).join(',')}}`;
  }
  throw new Error('CANONICAL_JSON_INVALID');
}

function proposalInput(input: EibDeploymentInputs): EibDeploymentInputs {
  return { correlationId: input.correlationId, image: input.image, serviceAccount: input.serviceAccount,
    secretProviderClass: input.secretProviderClass, serviceBusNamespace: input.serviceBusNamespace,
    credentialReferences: input.credentialReferences };
}

const CORRELATION = 'korenet.cloud/correlation-id';
const OWNER = 'korenet.cloud/eib-rollout';
export function renderEibIntegrationRolloutManifest(input: EibDeploymentInputs) {
  const resources = prepareEibDeploymentProposal(proposalInput(input)).resources;
  for (const resource of resources.items) {
    Object.assign(resource.metadata, {
      annotations: { [CORRELATION]: input.correlationId },
      labels: { app: EIB_DEPLOYMENT_NAME, [OWNER]: input.correlationId },
    });
    if (resource.kind === 'Deployment' && resource.spec.template) {
      Object.assign(resource.spec.template.metadata.labels, { [OWNER]: input.correlationId });
      Object.assign(resource.spec.template.metadata, { annotations: { [CORRELATION]: input.correlationId } });
      Object.assign(resource.spec.selector?.matchLabels ?? {}, { [OWNER]: input.correlationId });
    } else Object.assign(resource.spec.selector ?? {}, { [OWNER]: input.correlationId });
  }
  return resources;
}

export function hashEibIntegrationRolloutManifest(input: EibDeploymentInputs): string {
  return createHash('sha256').update(canonicalEibJson(renderEibIntegrationRolloutManifest(input))).digest('hex');
}

const defaultKubectl: EibKubectlRunner = (args, options) => new Promise((resolve) => {
  if (!process.env.KUBERNETES_SERVICE_HOST || !process.env.KUBERNETES_SERVICE_PORT) {
    resolve({ exitCode: null, stdout: '', outcomeUnknown: true });
    return;
  }
  const child = spawn('kubectl', [...args], { shell: false, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
  let stdout = '';
  let bytes = 0;
  let unknown = false;
  const timer = setTimeout(() => { unknown = true; child.kill('SIGKILL'); }, options.timeoutMs);
  child.stdout.on('data', (chunk: Buffer) => {
    bytes += chunk.length;
    if (bytes > options.maxBuffer) { unknown = true; child.kill('SIGKILL'); }
    else stdout += chunk.toString('utf8');
  });
  child.stderr.on('data', (chunk: Buffer) => {
    bytes += chunk.length;
    if (bytes > options.maxBuffer) { unknown = true; child.kill('SIGKILL'); }
  });
  child.stdin.on('error', () => { unknown = true; child.kill('SIGKILL'); });
  child.on('error', () => { clearTimeout(timer); resolve({ exitCode: null, stdout: '', outcomeUnknown: true }); });
  child.on('close', (exitCode) => {
    clearTimeout(timer); resolve({ exitCode, stdout, outcomeUnknown: unknown || exitCode === null });
  });
  child.stdin.end(options.stdin);
});

const resourceMetadata = z.object({
  name: z.literal(EIB_DEPLOYMENT_NAME), namespace: z.literal('default'), uid: z.string().uuid(),
  resourceVersion: z.string().min(1), generation: z.number().int().positive().optional(),
  annotations: z.record(z.string()), labels: z.record(z.string()),
});
const object = z.object({}).passthrough();
const list = z.object({ apiVersion: z.literal('v1'), kind: z.literal('List'), items: z.array(object) });
class RolloutFailure extends Error {
  constructor(readonly code: string, readonly unknownOutcome = false) { super(code); }
}
function fail(code: string, unknownOutcome = false): never { throw new RolloutFailure(code, unknownOutcome); }
function parse(text: string): unknown {
  try { return JSON.parse(text) as unknown; } catch { return fail('RESPONSE_INVALID'); }
}

function containsRenderedFields(actual: unknown, expected: unknown): boolean {
  if (Array.isArray(expected)) return Array.isArray(actual) && actual.length === expected.length
    && expected.every((item, index) => containsRenderedFields(actual[index], item));
  if (expected !== null && typeof expected === 'object') {
    if (actual === null || typeof actual !== 'object' || Array.isArray(actual)) return false;
    return Object.entries(expected).every(([key, entry]) =>
      containsRenderedFields((actual as Record<string, unknown>)[key], entry));
  }
  return actual === expected;
}

export async function dispatchEibIntegrationRolloutRunbookAsync(
  value: unknown, deps: EibIntegrationRolloutDependencies = {},
): Promise<EibIntegrationRolloutResult> {
  const created: Created[] = [];
  const cleanedUp: Created[] = [];
  let correlationId = randomUUID() as string;
  let executionAttempted = false;
  const result = (status: EibIntegrationRolloutStatus, code: string, cleanupCode?: string): EibIntegrationRolloutResult => ({
    status, code, correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
    eventType: 'eib.rollout.result', runbookId: EIB_DEPLOYMENT_PROPOSAL_ID, movesMoney: false,
    secretValuesRead: false, bankAuthenticationVerified: false, provenanceExternallyVerified: false,
    provenanceBinding: 'OPERATOR_BOUND_CLAIMS_ONLY', executionAttempted,
    created: [...created], cleanedUp: [...cleanedUp],
    ...(cleanupCode === undefined ? {} : { cleanupCode }),
  });
  const parsed = eibIntegrationRolloutInputSchema.safeParse(value);
  if (!parsed.success) return result('REJECTED', 'INPUT_INVALID');
  const input = parsed.data;
  correlationId = input.correlationId;
  const runner = deps.kubectl ?? defaultKubectl;
  const command = async (args: string[], stdin?: string, timeoutMs = 30_000): Promise<EibKubectlResult> => {
    try {
      return await runner(['--namespace=default', '--request-timeout=20s', ...args],
        { stdin, timeoutMs, maxBuffer: 2 * 1024 * 1024 });
    } catch { return { exitCode: null, stdout: '', outcomeUnknown: true }; }
  };
  const read = async (args: string[]): Promise<unknown> => {
    const response = await command(args);
    if (response.exitCode !== 0 || response.outcomeUnknown) fail('METADATA_READ_FAILED');
    return parse(response.stdout);
  };
  const owned = (valueToCheck: unknown, kind: Kind, uid?: string) => {
    const resource = z.object({ kind: z.literal(kind), metadata: resourceMetadata }).parse(valueToCheck);
    if (resource.metadata.annotations[CORRELATION] !== correlationId
      || resource.metadata.labels[OWNER] !== correlationId
      || (uid !== undefined && uid !== resource.metadata.uid)) fail('OWNERSHIP_MISMATCH');
    return resource.metadata;
  };
  const metadata = async (requireAbsent: boolean): Promise<string> => {
    const namespace = z.object({ apiVersion: z.literal('v1'), kind: z.literal('Namespace'),
      metadata: z.object({ name: z.literal('kube-system'), uid: z.string().uuid() }) })
      .parse(await read(['get', 'namespace', 'kube-system', '-o', 'json']));
    if (namespace.metadata.uid !== input.expectedClusterUid) fail('CLUSTER_UID_MISMATCH');
    for (const kind of ['deployment', 'service']) {
      const response = await command(['get', kind, EIB_DEPLOYMENT_NAME, '--ignore-not-found', '-o', 'json']);
      if (response.exitCode !== 0 || response.outcomeUnknown) fail('TARGET_READ_FAILED');
      if (requireAbsent) {
        const existing = created.find((resource) => resource.kind.toLowerCase() === kind);
        if (existing) owned(parse(response.stdout), existing.kind, existing.uid);
        else if (response.stdout.trim()) fail('UPDATE_UNSUPPORTED_REVIEWED_BASELINE_REQUIRED');
      }
    }
    const account = await read(['get', 'serviceaccount', input.serviceAccount, '-o', 'json']);
    const provider = await read(['get', 'secretproviderclass', input.secretProviderClass, '-o', 'json']);
    const checked = validateEibDeploymentPreflight(proposalInput(input),
      account as EibServiceAccountMetadata, provider as EibSecretProviderClassMetadata);
    if (!checked.metadataReferencesVerified) fail('REFERENCE_METADATA_NOT_VERIFIED');
    return canonicalEibJson({ account, provider });
  };
  const gate = async (phase: 'SERVER_DRY_RUN' | 'CREATE' | 'CLEANUP', resource?: Kind) => {
    if (!deps.beforeCommit || await deps.beforeCommit({ correlationId,
      runbookId: EIB_DEPLOYMENT_PROPOSAL_ID, phase, resource }) !== true) fail('BEFORE_COMMIT_REFUSED');
  };
  const mutation = async (args: string[], stdin: string) => {
    executionAttempted = true;
    const response = await command(args, stdin);
    if (response.outcomeUnknown || response.exitCode === null) fail('MUTATION_OUTCOME_UNKNOWN', true);
    if (response.exitCode !== 0) {
      let rejected = false;
      try {
        const status = z.object({ kind: z.literal('Status'), status: z.literal('Failure'),
          reason: z.enum(['AlreadyExists', 'Forbidden', 'Unauthorized', 'Invalid', 'NotFound', 'Conflict']) })
          .safeParse(JSON.parse(response.stdout) as unknown);
        rejected = status.success;
      } catch { rejected = false; }
      fail(rejected ? 'CREATE_REJECTED' : 'MUTATION_OUTCOME_UNKNOWN', !rejected);
    }
    return response.stdout;
  };
  try {
    if (hashEibIntegrationRolloutManifest(input) !== input.manifestSha256) fail('MANIFEST_HASH_MISMATCH');
    const resources = renderEibIntegrationRolloutManifest(input);
    const baseline = await metadata(true);
    if (!input.execute) return result('METADATA_VERIFIED_NO_EXECUTION', 'FIRST_INSTALL_METADATA_ONLY');
    await gate('SERVER_DRY_RUN');
    const dryRun = await command(['create', '--dry-run=server', '-f', '-', '-o', 'json'], canonicalEibJson(resources));
    if (dryRun.exitCode !== 0 || dryRun.outcomeUnknown) fail('SERVER_DRY_RUN_REJECTED');
    const dryItems = list.parse(parse(dryRun.stdout)).items;
    if (dryItems.length !== 2) fail('SERVER_DRY_RUN_RESPONSE_INVALID');
    for (const expected of resources.items) {
      const matches = dryItems.filter((item) => item.kind === expected.kind);
      if (matches.length !== 1 || !containsRenderedFields(matches[0], expected)) fail('SERVER_DRY_RUN_RESPONSE_INVALID');
      const returned = z.object({ metadata: z.object({ name: z.literal(EIB_DEPLOYMENT_NAME),
        namespace: z.literal('default'), annotations: z.record(z.string()), labels: z.record(z.string()) }),
      }).parse(matches[0]);
      if (returned.metadata.annotations[CORRELATION] !== correlationId
        || returned.metadata.labels[OWNER] !== correlationId) fail('SERVER_DRY_RUN_RESPONSE_INVALID');
    }
    for (const resource of resources.items) {
      const kind = resource.kind as Kind;
      if (await metadata(true) !== baseline) fail('IDENTITY_METADATA_CHANGED');
      await gate('CREATE', kind);
      const response = await mutation(['create', '-f', '-', '-o', 'json'], canonicalEibJson(resource));
      try {
        const evidence = owned(parse(response), kind);
        if (created.some((item) => item.uid === evidence.uid)) fail('CREATE_UID_DUPLICATE');
        created.push({ kind, uid: evidence.uid });
      } catch { fail('CREATE_EVIDENCE_INVALID', true); }
    }
    const rollout = await command(['rollout', 'status', `deployment/${EIB_DEPLOYMENT_NAME}`, '--timeout=120s'], undefined, 130_000);
    if (rollout.exitCode !== 0 || rollout.outcomeUnknown) fail('ROLLOUT_NOT_READY');
    const selector = `app=${EIB_DEPLOYMENT_NAME},${OWNER}=${correlationId}`;
    for (let observation = 0; observation < 2; observation += 1) {
      const deploymentValue = await read(['get', 'deployment', EIB_DEPLOYMENT_NAME, '-o', 'json']);
      const deploymentMeta = owned(deploymentValue, 'Deployment', created[0].uid);
      const deployment = z.object({ spec: z.object({ replicas: z.literal(2), template: z.object({ spec: z.object({
        serviceAccountName: z.literal(input.serviceAccount), containers: z.array(z.object({
          name: z.literal(EIB_DEPLOYMENT_NAME), image: z.literal(input.image),
        })).length(1),
      }) }) }), status: z.object({ observedGeneration: z.number(), replicas: z.literal(2),
        updatedReplicas: z.literal(2), readyReplicas: z.literal(2), availableReplicas: z.literal(2),
      }) }).parse(deploymentValue);
      if (deploymentMeta.generation !== deployment.status.observedGeneration) fail('GENERATION_NOT_OBSERVED');
      owned(await read(['get', 'service', EIB_DEPLOYMENT_NAME, '-o', 'json']), 'Service', created[1].uid);
      const ownerRef = z.object({ uid: z.string().uuid(), kind: z.string(), controller: z.boolean().optional() });
      const sets = z.object({ items: z.array(z.object({ metadata: z.object({ uid: z.string().uuid(),
        ownerReferences: z.array(ownerRef) }) })) }).parse(await read(['get', 'replicasets', '-l', selector, '-o', 'json']));
      const setUids = new Set(sets.items.filter((item) => item.metadata.ownerReferences.some((ref) =>
        ref.kind === 'Deployment' && ref.uid === created[0].uid && ref.controller === true)).map((item) => item.metadata.uid));
      const pods = z.object({ items: z.array(z.object({ metadata: z.object({ uid: z.string().uuid(),
        deletionTimestamp: z.string().optional(), ownerReferences: z.array(ownerRef) }),
      spec: z.object({ containers: z.array(z.object({ name: z.string(), image: z.string() })) }),
      status: z.object({ conditions: z.array(z.object({ type: z.string(), status: z.string() })),
        containerStatuses: z.array(z.object({ name: z.string(), ready: z.boolean(), image: z.string() })) }),
      })) }).parse(await read(['get', 'pods', '-l', selector, '-o', 'json']));
      const readyPods = new Set(pods.items.filter((pod) => !pod.metadata.deletionTimestamp
        && pod.metadata.ownerReferences.some((ref) => ref.kind === 'ReplicaSet' && ref.controller === true && setUids.has(ref.uid))
        && pod.spec.containers.length === 1 && pod.spec.containers[0].image === input.image
        && pod.status.conditions.some((condition) => condition.type === 'Ready' && condition.status === 'True')
        && pod.status.containerStatuses.some((container) => container.name === EIB_DEPLOYMENT_NAME
          && container.image === input.image && container.ready)).map((pod) => pod.metadata.uid));
      if (readyPods.size !== 2) fail('OWNED_PODS_NOT_READY');
      const slices = z.object({ items: z.array(z.object({
        metadata: z.object({ namespace: z.literal('default'), labels: z.record(z.string()), ownerReferences: z.array(ownerRef) }),
        ports: z.array(z.object({ port: z.number(), protocol: z.string().optional() })),
        endpoints: z.array(z.object({ addresses: z.array(z.string().min(1)),
          conditions: z.object({ ready: z.boolean(), terminating: z.boolean().optional() }),
          targetRef: z.object({ kind: z.literal('Pod'), namespace: z.literal('default'), uid: z.string().uuid() }),
        })),
      })) }).parse(await read(['get', 'endpointslices', '-l', `kubernetes.io/service-name=${EIB_DEPLOYMENT_NAME}`, '-o', 'json']));
      const endpointPods = new Set<string>();
      for (const slice of slices.items) {
        if (slice.metadata.labels['kubernetes.io/service-name'] !== EIB_DEPLOYMENT_NAME
          || !slice.metadata.ownerReferences.some((ref) => ref.kind === 'Service' && ref.uid === created[1].uid && ref.controller === true)
          || !slice.ports.some((port) => port.port === 8080 && (port.protocol ?? 'TCP') === 'TCP')) fail('ENDPOINT_SLICE_NOT_OWNED');
        for (const endpoint of slice.endpoints) {
          if (!endpoint.conditions.ready || endpoint.conditions.terminating || !endpoint.addresses.length
            || !readyPods.has(endpoint.targetRef.uid)) fail('ENDPOINT_NOT_READY_OR_OWNED');
          endpointPods.add(endpoint.targetRef.uid);
        }
      }
      if (endpointPods.size !== 2) fail('ENDPOINTS_NOT_READY');
      for (const path of ['/health', '/readyz']) {
        const response = await command(['get', '--raw', `/api/v1/namespaces/default/services/${EIB_DEPLOYMENT_NAME}:8080/proxy${path}`]);
        if (response.exitCode !== 0 || response.outcomeUnknown) fail('SERVICE_PROBE_FAILED');
        if (path === '/health') {
          if (response.stdout.trim() !== 'Healthy') fail('LIVENESS_NOT_HEALTHY');
        } else {
          z.object({ service: z.literal('EmiratesIslamicBank.Module'), status: z.literal('configured'),
            bankAuthenticationChecked: z.literal(false), configuration: z.object({ bankApis: z.literal(true),
              webhookSigning: z.literal(true), errorPublisher: z.literal(true), webhookReplayStore: z.literal(true) }),
          }).parse(parse(response.stdout));
        }
      }
    }
    return result('COMPLETED', 'FIRST_INSTALL_VERIFIED');
  } catch (error: unknown) {
    const code = error instanceof RolloutFailure ? error.code : 'VALIDATION_OR_GATE_FAILED';
    if (error instanceof RolloutFailure && error.unknownOutcome) return result('OUTCOME_UNKNOWN', code);
    if (!created.length) return result(executionAttempted ? 'FAILED' : 'REJECTED', code);
    try {
      for (const resource of [...created].reverse()) {
        await metadata(false);
        const current = owned(await read(['get', resource.kind.toLowerCase(), EIB_DEPLOYMENT_NAME, '-o', 'json']), resource.kind, resource.uid);
        await gate('CLEANUP', resource.kind);
        const path = resource.kind === 'Deployment'
          ? `/apis/apps/v1/namespaces/default/deployments/${EIB_DEPLOYMENT_NAME}`
          : `/api/v1/namespaces/default/services/${EIB_DEPLOYMENT_NAME}`;
        const deletion = await command(['delete', '--raw', path, '-f', '-'], canonicalEibJson({
          apiVersion: 'v1', kind: 'DeleteOptions', propagationPolicy: 'Foreground',
          preconditions: { uid: resource.uid, resourceVersion: current.resourceVersion },
        }));
        if (deletion.outcomeUnknown || deletion.exitCode === null) return result('OUTCOME_UNKNOWN', 'CLEANUP_OUTCOME_UNKNOWN');
        if (deletion.exitCode !== 0) fail('CLEANUP_FAILED');
        const confirmation = await command(['get', resource.kind.toLowerCase(), EIB_DEPLOYMENT_NAME, '--ignore-not-found', '-o', 'json']);
        if (confirmation.exitCode !== 0 || confirmation.outcomeUnknown || confirmation.stdout.trim()) fail('CLEANUP_NOT_CONFIRMED');
        cleanedUp.push(resource);
      }
      return result('FAILED_CLEANED_UP', code);
    } catch (cleanupError: unknown) {
      return result('PARTIAL_FAILURE_REQUIRES_RECONCILIATION', code,
        cleanupError instanceof RolloutFailure ? cleanupError.code : 'CLEANUP_VALIDATION_OR_GATE_FAILED');
    }
  }
}