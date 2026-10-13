import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { koreopsBindingManifests, koreopsBindingReferencesSchema } from './koreopsCredentialRunbook';
import type { NcdPortalCommandResult, NcdPortalRolloutResult } from './ncdPortalRolloutRunbook';

export const KOREOPS_READONLY_RUNBOOK_ID = 'RB-KOREOPS-READONLY-ROLLOUT-001';
const namespace = 'korenet-copilot';
const backendName = 'koreops-readonly';
const mcpName = 'mcp-koreops';
const sourceAnnotation = 'korenet.cloud/source-commit';
const correlationAnnotation = 'korenet.cloud/correlation-id';
const backendUrl = 'http://koreops-readonly.korenet-copilot.svc.cluster.local:8080';
const mcpRepository = 'korenetsacr\\.azurecr\\.io/mcp/koreops';
const referenceSchema = z.object({
  name: z.string().max(253).regex(/^[a-z0-9](?:[-a-z0-9]*[a-z0-9])?(?:\.[a-z0-9](?:[-a-z0-9]*[a-z0-9])?)*$/),
  key: z.string().min(1).max(253).regex(/^[A-Za-z0-9._-]+$/),
}).strict();
export const koreopsReadonlyParametersSchema = z.object({
  phase: z.enum(['bindings', 'backend', 'mcp']),
  execute: z.boolean().default(false),
  mountCredentialBindings: z.boolean().default(false),
  bindingReferences: koreopsBindingReferencesSchema.optional(),
  sourceCommit: z.string().regex(/^[a-f0-9]{40}$/),
  expectedMcpImage: z.string().regex(new RegExp(`^${mcpRepository}(?:@sha256:[a-f0-9]{64}|:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})$`)).optional(),
  backendImage: z.string().regex(/^korenetsacr\.azurecr\.io\/koreops-module@sha256:[a-f0-9]{64}$/).optional(),
  mcpImage: z.string().regex(new RegExp(`^${mcpRepository}@sha256:[a-f0-9]{64}$`)).optional(),
  serviceAccountName: z.literal('mcp-readonly-sa'),
  credentials: z.object({
    postgres: referenceSchema, jwt: referenceSchema, serviceBus: referenceSchema,
    encryption: referenceSchema, bearer: referenceSchema,
  }).strict(),
  executionIntentObject: z.object({
    runbookId: z.literal(KOREOPS_READONLY_RUNBOOK_ID),
    requestedAction: z.literal('DEPLOY_INTERNAL_KOREOPS'),
    movesMoney: z.literal(false),
  }).strict(),
}).strict().refine(value => (value.mountCredentialBindings || value.phase === 'bindings')
  ? !!value.bindingReferences : value.bindingReferences === undefined)
  .refine(value => value.phase === 'bindings'
    ? value.backendImage === undefined && value.mcpImage === undefined && value.expectedMcpImage === undefined
    : !!value.backendImage && !!value.mcpImage && !!value.expectedMcpImage);
type Parameters = z.infer<typeof koreopsReadonlyParametersSchema>;
type JsonObject = Record<string, unknown>;
export type KoreopsReadonlyKubectlRunner = (args: string[], input?: string) => NcdPortalCommandResult;
const resourceSchema = z.object({
  apiVersion: z.string().min(1), kind: z.string().min(1),
  metadata: z.object({
    name: z.string(), namespace: z.literal(namespace), uid: z.string().min(1),
    resourceVersion: z.string().min(1), generation: z.number().int().positive().optional(),
    annotations: z.record(z.string()).optional(), deletionTimestamp: z.string().nullish(),
  }).passthrough(),
  spec: z.record(z.unknown()), status: z.record(z.unknown()).optional(),
}).passthrough();
type Resource = z.infer<typeof resourceSchema>;
type Manifest = { apiVersion: string; kind: string; metadata: JsonObject; spec: JsonObject };
const envSchema = z.array(z.object({ name: z.string().min(1), value: z.string().optional(), valueFrom: z.record(z.unknown()).optional() }).passthrough());
const containerSchema = z.object({ name: z.string().min(1), image: z.string().min(1), env: envSchema.optional() }).passthrough();
const templateSchema = z.object({
  spec: z.object({ containers: z.array(containerSchema).min(1), initContainers: z.array(containerSchema).optional() }).passthrough(),
}).passthrough();
type Template = z.infer<typeof templateSchema>;
type Operation = { op: 'test' | 'add' | 'remove'; path: string; value?: unknown };
const mcpProbe = { httpGet: { path: '/readyz', port: 'health', scheme: 'HTTP' }, initialDelaySeconds: 10,
  periodSeconds: 15, timeoutSeconds: 12, failureThreshold: 3, successThreshold: 1 };
export function koreopsConnectionArgs(
  environment: NodeJS.ProcessEnv = process.env,
  readNamespace: () => string = () => readFileSync('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8'),
): string[] {
  if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT'])
    return ['--context', 'akskoreneet'];
  if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] || readNamespace().trim() !== namespace)
    throw new Error('Invalid KoreOps executor pod environment');
  return ['--kubeconfig=/dev/null'];
}
const defaultRunner: KoreopsReadonlyKubectlRunner = (args, input) => {
  const result = spawnSync('kubectl', [...koreopsConnectionArgs(), ...args.slice(2)], {
    input, encoding: 'utf8', timeout: args.includes('rollout') ? 330_000 : 60_000, maxBuffer: 4 * 1024 * 1024,
  });
  return { status: result.error ? null : result.status, stdout: String(result.stdout ?? ''), stderr: '' };
};

function credentialMount() { return { name: 'koreops-credentials', mountPath: '/mnt/secrets-store/koreops', readOnly: true }; }
function credentialVolume(name: string) {
  return { name: 'koreops-credentials', csi: { driver: 'secrets-store.csi.k8s.io', readOnly: true, volumeAttributes: { secretProviderClass: name } } };
}

function resources(parameters: Parameters, correlationId: string): Manifest[] {
  const backendImage = parameters.backendImage;
  if (!backendImage) throw new Error('Backend image required');
  const metadata = { name: backendName, namespace,
    annotations: { [sourceAnnotation]: parameters.sourceCommit, [correlationAnnotation]: correlationId } };
  const secretEnv = (name: string, reference: z.infer<typeof referenceSchema>) => ({ name, valueFrom: { secretKeyRef: reference } });
  return [
    { apiVersion: 'networking.k8s.io/v1', kind: 'NetworkPolicy', metadata, spec: {
      podSelector: { matchLabels: { app: backendName } }, policyTypes: ['Ingress'],
      ingress: [{ from: [{ podSelector: { matchLabels: { app: mcpName } } }], ports: [{ protocol: 'TCP', port: 8080 }] }],
    } },
    { apiVersion: 'v1', kind: 'Service', metadata, spec: {
      type: 'ClusterIP', selector: { app: backendName }, ports: [{ name: 'http', port: 8080, targetPort: 'http' }],
    } },
    { apiVersion: 'apps/v1', kind: 'Deployment', metadata: { ...metadata, labels: { app: backendName } }, spec: {
      replicas: 1, progressDeadlineSeconds: 300,
      strategy: { type: 'RollingUpdate', rollingUpdate: { maxSurge: 1, maxUnavailable: 0 } },
      selector: { matchLabels: { app: backendName } }, template: {
        metadata: { labels: { app: backendName, 'azure.workload.identity/use': 'true' } }, spec: {
          serviceAccountName: parameters.serviceAccountName,
          securityContext: { runAsNonRoot: true, runAsUser: 1654, runAsGroup: 1654, fsGroup: 1654, seccompProfile: { type: 'RuntimeDefault' } },
          containers: [{ name: backendName, image: backendImage, imagePullPolicy: 'IfNotPresent',
            securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
            ports: [{ name: 'http', containerPort: 8080 }], env: [
              { name: 'ASPNETCORE_ENVIRONMENT', value: 'Production' }, { name: 'ASPNETCORE_URLS', value: 'http://+:8080' },
              secretEnv('KORENET_SQL_CONNECTION_STRING', parameters.credentials.postgres),
              secretEnv('KORENET_JWT_SECRET', parameters.credentials.jwt),
              secretEnv('SERVICEBUS_CONNECTION_STRING', parameters.credentials.serviceBus),
              secretEnv('Encryption__Key', parameters.credentials.encryption),
            ],
            livenessProbe: { httpGet: { path: '/health/live', port: 'http' }, initialDelaySeconds: 15, periodSeconds: 20, timeoutSeconds: 2 },
            startupProbe: { httpGet: { path: '/health/live', port: 'http' }, periodSeconds: 5, timeoutSeconds: 2, failureThreshold: 30 },
            readinessProbe: { httpGet: { path: '/health/ready', port: 'http' }, initialDelaySeconds: 5, periodSeconds: 15, timeoutSeconds: 12 },
            resources: { requests: { cpu: '100m', memory: '256Mi' }, limits: { cpu: '500m', memory: '1Gi' } },
            volumeMounts: [{ name: 'tmp', mountPath: '/tmp' }, ...(parameters.mountCredentialBindings ? [credentialMount()] : [])],
          }], volumes: [{ name: 'tmp', emptyDir: { medium: 'Memory', sizeLimit: '64Mi' } },
            ...(parameters.mountCredentialBindings ? [credentialVolume(parameters.credentials.jwt.name)] : [])],
        },
      },
    } },
  ];
}

function clone<Value>(value: Value): Value { return JSON.parse(JSON.stringify(value)) as Value; }
function object(value: unknown): JsonObject { return z.record(z.unknown()).parse(value); }
function template(resource: Resource): Template {
  const value = templateSchema.parse(resource.spec.template);
  const containers = [...value.spec.containers, ...(value.spec.initContainers ?? [])];
  if (new Set(containers.map(container => container.name)).size !== containers.length) throw new Error('Duplicate containers');
  for (const container of containers) {
    const env = container.env ?? [];
    if (new Set(env.map(entry => entry.name)).size !== env.length ||
        env.some(entry => entry.value !== undefined && entry.valueFrom !== undefined)) throw new Error('Ambiguous environment');
  }
  return value;
}
function ready(resource: Resource): boolean {
  const replicas = z.number().int().positive().safeParse(resource.spec.replicas);
  const status = resource.status;
  return replicas.success && !!status && typeof resource.metadata.generation === 'number' &&
    typeof status.observedGeneration === 'number' && status.observedGeneration >= resource.metadata.generation &&
    status.replicas === replicas.data && status.readyReplicas === replicas.data && status.updatedReplicas === replicas.data &&
    status.availableReplicas === replicas.data;
}
function normalizedSpec(resource: Manifest | Resource): JsonObject {
  const spec = clone(resource.spec);
  const dropDefault = (record: JsonObject, key: string, value: unknown): void => {
    if (isDeepStrictEqual(record[key], value)) delete record[key];
  };
  if (resource.kind === 'Service') {
    delete spec.clusterIP;
    delete spec.clusterIPs;
    dropDefault(spec, 'ipFamilies', ['IPv4']);
    dropDefault(spec, 'ipFamilyPolicy', 'SingleStack');
    dropDefault(spec, 'internalTrafficPolicy', 'Cluster');
    dropDefault(spec, 'sessionAffinity', 'None');
    for (const port of z.array(z.record(z.unknown())).parse(spec.ports)) dropDefault(port, 'protocol', 'TCP');
    spec.ports = z.array(z.record(z.unknown())).parse(spec.ports).map(port => {
      dropDefault(port, 'protocol', 'TCP'); return port;
    });
  }
  if (resource.kind === 'Deployment') {
    dropDefault(spec, 'revisionHistoryLimit', 10);
    dropDefault(spec, 'paused', false);
    const podTemplate = object(spec.template);
    const metadata = object(podTemplate.metadata);
    dropDefault(metadata, 'creationTimestamp', null);
    podTemplate.metadata = metadata;
    const pod = object(podTemplate.spec);
    for (const [key, value] of Object.entries({ dnsPolicy: 'ClusterFirst', restartPolicy: 'Always', schedulerName: 'default-scheduler',
      terminationGracePeriodSeconds: 30, enableServiceLinks: true, serviceAccount: 'mcp-readonly-sa' })) dropDefault(pod, key, value);
    pod.containers = z.array(z.record(z.unknown())).parse(pod.containers).map(container => {
      dropDefault(container, 'terminationMessagePath', '/dev/termination-log');
      dropDefault(container, 'terminationMessagePolicy', 'File');
      container.ports = z.array(z.record(z.unknown())).parse(container.ports).map(port => {
        dropDefault(port, 'protocol', 'TCP'); return port;
      });
      for (const key of ['livenessProbe', 'readinessProbe', 'startupProbe']) {
        const probe = object(container[key]);
        dropDefault(probe, 'initialDelaySeconds', 0);
        dropDefault(probe, 'successThreshold', 1);
        dropDefault(probe, 'failureThreshold', 3);
        const httpGet = object(probe.httpGet);
        dropDefault(httpGet, 'scheme', 'HTTP'); probe.httpGet = httpGet; container[key] = probe;
      }
      return container;
    });
    podTemplate.spec = pod; spec.template = podTemplate;
  }
  return spec;
}
function approvedBackend(resource: Resource, desired: Manifest, requireReady: boolean): void {
  if (!isDeepStrictEqual(normalizedSpec(resource), normalizedSpec(desired)) ||
      resource.metadata.annotations?.[sourceAnnotation] !== object(desired.metadata.annotations)[sourceAnnotation]) throw new Error('Backend spec mismatch');
  if (resource.kind === 'Deployment') {
    template(resource);
    if (requireReady && !ready(resource)) throw new Error('Backend not ready');
  }
  if (resource.kind === 'Service' && requireReady) {
    const address = z.string().ip().parse(resource.spec.clusterIP);
    if (!isDeepStrictEqual(resource.spec.clusterIPs, [address])) throw new Error('Invalid ClusterIP');
  }
}

export function dispatchKoreopsReadonlyRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, runner: KoreopsReadonlyKubectlRunner = defaultRunner,
): NcdPortalRolloutResult {
  const parsed = koreopsReadonlyParametersSchema.safeParse(parameters);
  const outcome = (ok: boolean, detail: string, recoveryRequired: string[] = []): NcdPortalRolloutResult => ({
    status: ok ? 'COMPLETED' : 'FAILED', exitCode: ok ? 0 : 1, stderrTail: ok ? '' : detail,
    stdoutTail: JSON.stringify({ correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
      eventType: ok ? 'KOREOPS_READONLY_ROLLOUT_RESULT' : 'RUNBOOK_EXECUTION_FAILED', runbookId,
      sourceCommit: parsed.success ? parsed.data.sourceCommit : undefined, detail, recoveryRequired,
      operationalCredentialValidation: 'REQUIRED: references do not establish credential validity or authenticated end-to-end connectivity',
      bankStatus: 'NOT_VERIFIED', approvalBoundary: 'Outer executor must verify signed parameters, source binding and PNR before dispatch',
    }),
  });
  if (runbookId !== KOREOPS_READONLY_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !parsed.success) return outcome(false, 'Invalid KoreOps read-only request');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return outcome(false, 'Confirmation mismatch');
  const request = parsed.data;
  const run = (args: string[], input?: unknown): string => {
    const result = runner(['--context', 'akskoreneet', '-n', namespace, '--request-timeout=30s', ...args],
      input === undefined ? undefined : JSON.stringify(input));
    if (result.status !== 0) throw new Error('Kubernetes operation failed');
    return result.stdout;
  };
  const read = (kind: string, name: string, absentAllowed = false): Resource | undefined => {
    const text = run(['get', kind, name, ...(absentAllowed ? ['--ignore-not-found'] : []), '-o', 'json']);
    if (absentAllowed && text.trim() === '') return undefined;
    const resource = resourceSchema.parse(JSON.parse(text));
    const version = kind === 'Deployment' ? 'apps/v1' : kind === 'NetworkPolicy' ? 'networking.k8s.io/v1' : 'v1';
    if (resource.metadata.name !== name || resource.kind !== kind || resource.apiVersion !== version || resource.metadata.deletionTimestamp) throw new Error('Unexpected resource');
    return resource;
  };
  const wait = (name: string): void => { run(['rollout', 'status', `deployment/${name}`, '--timeout=300s']); };
  const patch = (resource: Resource, operations: Operation[], dryRun = false): void => {
    run(['patch', resource.kind, resource.metadata.name, '--type=json', '--patch', JSON.stringify([
      { op: 'test', path: '/metadata/uid', value: resource.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: resource.metadata.resourceVersion }, ...operations,
    ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
  };
  let manifests: Manifest[] | undefined;
  const desired = (): Manifest[] => (manifests ??= resources(request, correlationId));
  const attemptedCreates: string[] = [];
  const changes: Array<{ before: Resource; candidate: JsonObject; operations: Operation[]; attempted: boolean }> = [];
  let stage = 'preflight';
  try {
    const identity = z.object({ metadata: z.object({ name: z.literal('mcp-readonly-sa'), namespace: z.literal(namespace),
      deletionTimestamp: z.null().optional(), annotations: z.object({ 'azure.workload.identity/client-id': z.string().uuid() }).passthrough(),
    }).passthrough() }).parse(JSON.parse(run(['get', 'serviceaccount', request.serviceAccountName, '-o', 'json'])));
    if (!identity.metadata.annotations['azure.workload.identity/client-id']) throw new Error('Identity unavailable');
    if (request.bindingReferences) {
      const bindings = koreopsBindingManifests(request.bindingReferences, correlationId);
      if (identity.metadata.annotations['azure.workload.identity/client-id'] !== bindings[0].spec.parameters.clientID ||
          !isDeepStrictEqual(request.credentials.jwt, { name: bindings[0].metadata.name, key: 'jwt-signing-key' }) ||
          !isDeepStrictEqual(request.credentials.encryption, { name: bindings[0].metadata.name, key: 'aes256-key' }) ||
          !isDeepStrictEqual(request.credentials.bearer, { name: bindings[1].metadata.name, key: 'mcp-bearer' })) throw new Error('Binding reference mismatch');
      const missing = [];
      const verifyBinding = (text: string, desiredBinding: typeof bindings[number]): void => {
        const binding = object(JSON.parse(text));
        const metadata = object(binding.metadata);
        if (binding.apiVersion !== desiredBinding.apiVersion || binding.kind !== desiredBinding.kind ||
            metadata.name !== desiredBinding.metadata.name || metadata.namespace !== namespace || metadata.deletionTimestamp ||
            !isDeepStrictEqual(binding.spec, desiredBinding.spec)) throw new Error('Credential binding mismatch');
      };
      for (const binding of bindings) {
        const text = run(['get', 'secretproviderclass', binding.metadata.name, '--ignore-not-found', '-o', 'json']);
        if (text.trim()) verifyBinding(text, binding);
        else if (request.phase === 'bindings') missing.push(binding);
        else throw new Error('Credential binding missing');
      }
      if (request.phase === 'bindings') {
        stage = 'binding server dry-run';
        for (const binding of missing) run(['create', '-f', '-', '--dry-run=server', '-o', 'name'], binding);
        if (!request.execute) return outcome(true, 'DRY_RUN: version-pinned bindings validated; no credentials read or workloads changed');
        for (const binding of missing) {
          stage = 'binding creation';
          attemptedCreates.push(`SecretProviderClass/${binding.metadata.name}`);
          run(['create', '-f', '-', '-o', 'name'], binding);
        }
        for (const binding of bindings) verifyBinding(run(['get', 'secretproviderclass', binding.metadata.name, '-o', 'json']), binding);
        return outcome(true, 'APPLIED: exact version-pinned bindings verified; no workloads changed; CSI access and token validity not tested');
      }
    }
    for (const reference of Object.values(request.credentials)) {
      if (request.mountCredentialBindings && [request.credentials.jwt, request.credentials.encryption, request.credentials.bearer].includes(reference)) continue;
      const presence = run(['get', 'secret', reference.name, '-o', 'go-template',
        `--template={{if index .data ${JSON.stringify(reference.key)}}}nonempty{{else}}empty{{end}}`]);
      if (presence.trim() !== 'nonempty') throw new Error('Credential reference unavailable');
    }
    if (request.phase === 'backend') {
      for (const manifest of desired()) if (read(manifest.kind, backendName, true)) throw new Error('Backend resource exists');
      stage = 'backend server dry-run';
      for (const manifest of desired()) run(['create', '-f', '-', '--dry-run=server', '-o', 'name'], manifest);
      if (!request.execute) return outcome(true, 'DRY_RUN: backend creation validated by server; references nonempty; connectivity and credential validity not tested');
      for (const manifest of desired()) {
        stage = `create ${manifest.kind}/${backendName}`;
        attemptedCreates.push(`${manifest.kind}/${backendName}`);
        run(['create', '-f', '-', '-o', 'name'], manifest);
        const created = read(manifest.kind, backendName)!;
        if (created.metadata.annotations?.[correlationAnnotation] !== correlationId) throw new Error('Create ownership mismatch');
        approvedBackend(created, manifest, false);
      }
      stage = 'backend rollout verification';
      wait(backendName);
      for (const manifest of desired()) {
        const current = read(manifest.kind, backendName)!;
        if (current.metadata.annotations?.[correlationAnnotation] !== correlationId) throw new Error('Ownership changed');
        approvedBackend(current, manifest, true);
      }
      return outcome(true, 'APPLIED: internal backend spec and updated ready replicas verified; operational credential validation still required');
    }
    const verifyBackend = (): void => {
      for (const manifest of desired()) approvedBackend(read(manifest.kind, backendName)!, manifest, true);
    };
    const mcpImage = request.mcpImage;
    if (!mcpImage || !request.expectedMcpImage) throw new Error('MCP images required');
    verifyBackend();
    const deployment = read('Deployment', mcpName)!;
    const service = read('Service', mcpName)!;
    const previous = template(deployment);
    const index = previous.spec.containers.findIndex(container => container.name === mcpName);
    if (index < 0 || previous.spec.containers[index].image !== request.expectedMcpImage ||
        !z.number().int().positive().safeParse(deployment.spec.replicas).success || deployment.spec.paused === true) throw new Error('MCP baseline mismatch');
    const ports = z.array(z.object({ name: z.string().optional(), containerPort: z.number().int().min(1).max(65535), protocol: z.literal('TCP').optional() }).passthrough())
      .parse(previous.spec.containers[index].ports);
    if (ports.filter(port => port.name === 'health').length !== 1 ||
        new Set(ports.filter(port => port.name).map(port => port.name)).size !== ports.filter(port => port.name).length ||
        service.spec.type !== 'ClusterIP' || !isDeepStrictEqual(service.spec.selector, { app: mcpName }) ||
        !['None', 'ClientIP', undefined].includes(service.spec.sessionAffinity as string | undefined)) throw new Error('MCP service or health port mismatch');
    const candidate = clone(previous);
    const container = candidate.spec.containers[index];
    const entries = [
      { name: 'KOREOPS_API_URL', value: backendUrl }, { name: 'HTTP_TIMEOUT_MS', value: '10000' },
      { name: 'API_TOKEN', valueFrom: { secretKeyRef: request.credentials.bearer } },
    ];
    const env = container.env ?? [];
    for (const entry of entries) {
      const position = env.findIndex(existing => existing.name === entry.name);
      if (position < 0) env.push(entry); else env[position] = entry;
    }
    container.env = env; container.image = mcpImage; container.readinessProbe = clone(mcpProbe);
    container.startupProbe = { httpGet: { path: '/health/live', port: 'health', scheme: 'HTTP' },
      periodSeconds: 5, timeoutSeconds: 2, failureThreshold: 30, successThreshold: 1, initialDelaySeconds: 0 };
    if (request.mountCredentialBindings) {
      const volumes = z.array(z.record(z.unknown())).parse(candidate.spec.volumes ?? []);
      const mounts = z.array(z.record(z.unknown())).parse(container.volumeMounts ?? []);
      const dedicated = volumes.filter(volume => volume.name === 'koreops-credentials');
      const dedicatedMounts = mounts.filter(mount => mount.name === 'koreops-credentials' || mount.mountPath === '/mnt/secrets-store/koreops');
      if (dedicated.length || dedicatedMounts.length) {
        const priorToken = previous.spec.containers[index].env?.find(entry => entry.name === 'API_TOKEN');
        const priorReference = referenceSchema.parse(object(priorToken?.valueFrom).secretKeyRef);
        if (!/^koreops-[a-f0-9]{32}-mcp$/.test(priorReference.name) || priorReference.key !== 'mcp-bearer' ||
            !isDeepStrictEqual(dedicated, [credentialVolume(priorReference.name)]) ||
            !isDeepStrictEqual(dedicatedMounts, [credentialMount()])) throw new Error('Existing credential mount mismatch');
        const otherContainers = [...candidate.spec.containers.filter((_, position) => position !== index), ...(candidate.spec.initContainers ?? [])];
        if (otherContainers.some(other => z.array(z.record(z.unknown())).parse(other.volumeMounts ?? [])
          .some(mount => mount.name === 'koreops-credentials'))) throw new Error('Credential volume shared with another container');
      }
      candidate.spec.volumes = [...volumes.filter(volume => volume.name !== 'koreops-credentials'), credentialVolume(request.credentials.bearer.name)];
      container.volumeMounts = [...mounts.filter(mount => mount.name !== 'koreops-credentials'), credentialMount()];
    }
    const prefix = `/spec/template/spec/containers/${index}`;
    const templateOperations: Operation[] = [
      { op: 'test', path: '/spec/template', value: previous },
      { op: 'add', path: `${prefix}/image`, value: container.image },
      { op: 'add', path: `${prefix}/env`, value: container.env },
      { op: 'add', path: `${prefix}/readinessProbe`, value: container.readinessProbe },
      { op: 'add', path: `${prefix}/startupProbe`, value: container.startupProbe },
    ];
    if (request.mountCredentialBindings) templateOperations.push(
      { op: 'add', path: '/spec/template/spec/volumes', value: candidate.spec.volumes },
      { op: 'add', path: `${prefix}/volumeMounts`, value: container.volumeMounts },
    );
    const affinityConfig = service.spec.sessionAffinityConfig ?? { clientIP: { timeoutSeconds: 10800 } };
    changes.push({ before: service, candidate: { ...clone(service.spec), sessionAffinity: 'ClientIP', sessionAffinityConfig: clone(affinityConfig) },
      operations: [
        { op: 'add', path: '/spec/sessionAffinity', value: 'ClientIP' },
        { op: 'add', path: '/spec/sessionAffinityConfig', value: affinityConfig },
      ], attempted: false });
    changes.push({ before: deployment, candidate: { ...clone(deployment.spec), template: candidate }, operations: templateOperations, attempted: false });
    stage = 'MCP server dry-run';
    for (const change of changes) patch(change.before, change.operations, true);
    if (!request.execute) return outcome(true, 'DRY_RUN: MCP patches validated by server; references nonempty; connectivity and credential validity not tested');
    for (const change of changes) {
      stage = `patch ${change.before.kind}/${mcpName}`;
      change.attempted = true;
      patch(change.before, change.operations);
    }
    stage = 'MCP rollout verification';
    wait(mcpName);
    for (const change of changes) {
      const current = read(change.before.kind, mcpName)!;
      if (current.metadata.uid !== change.before.metadata.uid || !isDeepStrictEqual(current.spec, change.candidate) ||
          (current.kind === 'Deployment' && !ready(current))) throw new Error('MCP post-state mismatch');
    }
    verifyBackend();
    return outcome(true, 'APPLIED: MCP spec, affinity and updated ready replicas verified; operational credential validation still required');
  } catch {
    if (attemptedCreates.length) return outcome(false, `KoreOps failed during ${stage}; creation may have succeeded; no automatic deletion; operator recovery required`, attemptedCreates);
    const recovery: string[] = [];
    for (const change of [...changes].reverse().filter(entry => entry.attempted)) {
      try {
        const current = read(change.before.kind, mcpName)!;
        if (current.metadata.uid !== change.before.metadata.uid) throw new Error('Resource replaced');
        if (isDeepStrictEqual(current.spec, change.before.spec)) continue;
        if (!isDeepStrictEqual(current.spec, change.candidate)) throw new Error('Concurrent spec change');
        const fields = current.kind === 'Deployment' ? ['template'] : ['sessionAffinity', 'sessionAffinityConfig'];
        const operations: Operation[] = [{ op: 'test', path: '/spec', value: change.candidate }];
        for (const field of fields) {
          if (Object.prototype.hasOwnProperty.call(change.before.spec, field)) operations.push({ op: 'add', path: `/spec/${field}`, value: change.before.spec[field] });
          else if (Object.prototype.hasOwnProperty.call(current.spec, field)) operations.push({ op: 'remove', path: `/spec/${field}` });
        }
        patch(current, operations);
        const restored = read(current.kind, mcpName)!;
        if (restored.metadata.uid !== change.before.metadata.uid || !isDeepStrictEqual(restored.spec, change.before.spec)) throw new Error('Rollback verification failed');
      } catch { recovery.push(`${change.before.kind}/${mcpName}`); }
    }
    return outcome(false, `KoreOps failed during ${stage}; ${recovery.length ? 'rollback refused or failed; operator recovery required' : changes.some(change => change.attempted) ? 'original specs retained or restored; baseline health unverified' : 'no live mutation attempted'}`, recovery);
  }
}