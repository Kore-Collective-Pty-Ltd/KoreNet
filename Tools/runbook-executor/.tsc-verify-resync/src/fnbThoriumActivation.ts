import { z } from 'zod';
import { isDeepStrictEqual } from 'node:util';
import path from 'node:path';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { ApprovalEnvelope, loadTrustedAuthoritiesFromEnv } from './approvalEnvelope';
import { executorDnsKube, executorDnsPreflight, verifyExecutorConfigurationEvidence,
  verifyExecutorConfigurationHandoff } from './executorPnrDnsRepairRunbook';
import type { ActivationPatchOperation } from './fnbR1Activation';

export const FNB_THORIUM_ACTIVATION_RUNBOOK_ID = 'RB-FNB-THORIUM-ACTIVATION-001';
const imageSchema = z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/);
export const thoriumActivationParametersSchema = z.object({
  image: imageSchema,
  expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().min(1),
  expectedClusterUid: z.string().uuid(),
  emptyEvidenceBundle: z.string().min(1).max(32768),
  exportCorrelationId: z.string().uuid(),
  bundleSha256: z.string().regex(/^[a-f0-9]{64}$/),
  recoveryCopyVerified: z.literal(true),
  executionQuiesced: z.literal(true),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(FNB_THORIUM_ACTIVATION_RUNBOOK_ID),
    requestedAction: z.literal('ACTIVATE_FNB_THORIUM_CONFIGURATION'),
    financialExecution: z.literal(false),
  }).strict(),
}).strict();

const envSchema = z.array(z.object({ name: z.string().min(1) }).passthrough())
  .refine(entries => new Set(entries.map(entry => entry.name)).size === entries.length, 'Duplicate environment names');
const deploymentSchema = z.object({
  apiVersion: z.literal('apps/v1'), kind: z.literal('Deployment'),
  metadata: z.object({ name: z.literal('mcp-runbook-executor'), namespace: z.literal('korenet-copilot'),
    uid: z.string().uuid(), resourceVersion: z.string().min(1), generation: z.number().int().positive() }),
  spec: z.object({ replicas: z.number().int().positive(), paused: z.boolean().optional(),
    template: z.object({ spec: z.object({ serviceAccountName: z.literal('mcp-runbook-executor-sa'),
      containers: z.array(z.object({ name: z.string(), image: z.string(), env: envSchema.optional() }))
        .refine(entries => new Set(entries.map(entry => entry.name)).size === entries.length, 'Duplicate containers'),
    }) }) }),
  status: z.object({ observedGeneration: z.number().int(), replicas: z.number().int(),
    updatedReplicas: z.number().int(), readyReplicas: z.number().int(), availableReplicas: z.number().int() }),
});

export function buildFnbThoriumActivation(deploymentInput: unknown, parametersInput: unknown, correlationId: string) {
  z.string().uuid().parse(correlationId);
  const parameters = thoriumActivationParametersSchema.parse(parametersInput);
  const deployment = deploymentSchema.parse(deploymentInput);
  if (deployment.metadata.uid !== parameters.expectedDeploymentUid
    || deployment.metadata.resourceVersion !== parameters.expectedResourceVersion) {
    throw new Error('Thorium activation deployment snapshot is stale');
  }
  if (deployment.spec.paused || deployment.status.observedGeneration !== deployment.metadata.generation
    || [deployment.status.replicas, deployment.status.updatedReplicas, deployment.status.readyReplicas,
      deployment.status.availableReplicas].some(count => count !== deployment.spec.replicas)) {
    throw new Error('Thorium activation requires a stable running deployment');
  }
  const index = deployment.spec.template.spec.containers.findIndex(entry => entry.name === 'mcp-runbook-executor');
  const container = deployment.spec.template.spec.containers[index];
  if (!container || container.image !== parameters.image) throw new Error('Thorium activation must preserve the approved running image');
  const env = container.env ?? [];
  for (const [name, key] of [['FNB_QA_CLIENT_ID', 'client-id'], ['FNB_QA_CLIENT_SECRET', 'client-secret'],
    ['FNB_QA_ACCOUNT_ID', 'account-id']] as const) {
    const entry = env.find(value => value.name === name);
    const expected = { name, valueFrom: { secretKeyRef: { name: 'runbook-executor-fnb-r1-qa', key } } };
    if (!entry || !isDeepStrictEqual(entry, expected)) {
      throw new Error('Thorium activation requires existing canonical QA credential references');
    }
  }
  const tenant = env.find(entry => entry.name === 'EXECUTOR_TENANT_ID');
  if (tenant?.value !== 'c44685be-fd01-4433-a3b6-c46d3e11b82c' || tenant.valueFrom) {
    throw new Error('Thorium activation tenant configuration mismatch');
  }
  const base = `/spec/template/spec/containers/${index}`;
  const patch: ActivationPatchOperation[] = [
    { op: 'test', path: '/metadata/uid', value: parameters.expectedDeploymentUid },
    { op: 'test', path: '/metadata/resourceVersion', value: parameters.expectedResourceVersion },
    { op: 'test', path: `${base}/image`, value: parameters.image },
  ];
  for (const desired of [{ name: 'RUNBOOK_DISABLE_FNB_THORIUM_EFT', value: 'false' },
    { name: 'FNB_THORIUM_ALLOW_SEND', value: 'true' }]) {
    const envIndex = env.findIndex(entry => entry.name === desired.name);
    if (envIndex < 0) patch.push({ op: 'add', path: `${base}/env/-`, value: desired });
    else if (JSON.stringify(env[envIndex]) !== JSON.stringify(desired)) {
      patch.push({ op: 'replace', path: `${base}/env/${envIndex}`, value: desired });
    }
  }
  return { status: 'PREPARED_NOT_APPLIED' as const, correlationId, paymentSubmitted: false as const,
    image: parameters.image, exportCorrelationId: parameters.exportCorrelationId,
    bundleSha256: parameters.bundleSha256, deploymentPatch: patch };
}

type Parameters = z.infer<typeof thoriumActivationParametersSchema>;
const namespace = 'korenet-copilot';
const deploymentName = 'mcp-runbook-executor';
const record = z.record(z.unknown());
const records = z.array(record);
export type ThoriumActivationDependencies = {
  kube: (args: string[], input?: string) => string;
  authorize: () => void;
  preflight: (url: string) => Promise<void>;
  audit: (eventType: string, status: string) => Promise<void>;
};
function requireValue(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message);
}
function deploymentParts(input: unknown) {
  const deployment = z.object({ metadata: record, spec: record, status: record }).passthrough().parse(input);
  const template = record.parse(deployment.spec['template']);
  const pod = record.parse(template['spec']);
  const containers = records.parse(pod['containers']);
  const index = containers.findIndex(container => container['name'] === deploymentName);
  const container = containers[index];
  requireValue(container, 'Executor container missing');
  const env = records.parse(container['env']);
  return { deployment, template, pod, containers, container, index, env };
}
function preflightUrl(env: Record<string, unknown>[]) {
  const entry = env.find(value => value['name'] === 'PNR_PREFLIGHT_URL');
  requireValue(entry && !entry['valueFrom'] && typeof entry['value'] === 'string'
    && /^http:\/\/koreops-pnr\.korenet\.svc\.cluster\.local\.?(:8080)$/.test(entry['value']), 'Unexpected PNR endpoint');
  return entry['value'];
}
function enabled(env: Record<string, unknown>[]) {
  const flag = env.find(entry => entry['name'] === 'RUNBOOK_DISABLE_FNB_THORIUM_ACTIVATION');
  requireValue(!flag || (flag['value'] === 'false' && !flag['valueFrom']), 'Thorium activation disabled');
}

export function buildThoriumActivationJob(deploymentInput: unknown, parameters: Record<string, unknown>,
  approvalEnvelope: ApprovalEnvelope, correlationId: string) {
  const parsed = thoriumActivationParametersSchema.parse(parameters);
  const { env, container } = deploymentParts(deploymentInput);
  enabled(env);
  const select = (name: string, secret = false) => {
    const matches = env.filter(entry => entry['name'] === name);
    if (matches.length === 0 && name === 'SERVICE_BUS_NAMESPACE_FQDN') {
      const imports = records.parse(container['envFrom'] ?? []);
      requireValue(imports.length === 1 && isDeepStrictEqual(imports[0],
        { configMapRef: { name: 'mcp-common-config' } }), 'Worker audit configuration source ambiguous or missing');
      return { name, valueFrom: { configMapKeyRef: { name: 'mcp-common-config', key: name, optional: false } } };
    }
    requireValue(matches.length === 1, 'Worker audit or approval configuration missing');
    if (secret) requireValue(!('value' in matches[0]!)
      && record.parse(matches[0]!['valueFrom'])['secretKeyRef'], 'Worker secret must use existing reference');
    return structuredClone(matches[0]!);
  };
  return { apiVersion: 'batch/v1', kind: 'Job',
    metadata: { name: `fnb-thorium-${correlationId}`, namespace,
      annotations: { 'korenet.cloud/correlation-id': correlationId } },
    spec: { backoffLimit: 0, activeDeadlineSeconds: 900,
      template: { metadata: { labels: { 'azure.workload.identity/use': 'true' } }, spec: {
        serviceAccountName: 'mcp-runbook-executor-sa', restartPolicy: 'Never', automountServiceAccountToken: true,
        securityContext: { runAsNonRoot: true, runAsUser: 1000, runAsGroup: 1000, seccompProfile: { type: 'RuntimeDefault' } },
        containers: [{ name: 'activation', image: parsed.image,
          command: ['node', path.join(__dirname, 'fnbThoriumActivation.js')],
          env: [select('PNR_PREFLIGHT_TOKEN', true), select('TEAMS_WEBHOOK_URL', true),
            select('SERVICE_BUS_NAMESPACE_FQDN'), select('KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON'),
            { name: 'THORIUM_ACTIVATION_PARAMETERS', value: JSON.stringify(parameters) },
            { name: 'THORIUM_ACTIVATION_APPROVAL', value: JSON.stringify(approvalEnvelope) },
            { name: 'THORIUM_ACTIVATION_CORRELATION', value: correlationId }],
          securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
          resources: { requests: { cpu: '100m', memory: '128Mi' }, limits: { cpu: '500m', memory: '512Mi' } },
          volumeMounts: [{ name: 'tmp', mountPath: '/tmp' }],
        }], volumes: [{ name: 'tmp', emptyDir: {} }],
      } } },
  };
}

export async function dispatchThoriumActivation(correlationId: string, confirmationPhrase: string,
  parametersInput: Record<string, unknown>, envelope: ApprovalEnvelope, dependencies: ThoriumActivationDependencies,
  detached = true) {
  let attempted = false;
  let recovered = false;
  try {
    requireValue(confirmationPhrase === `CONFIRM RUNBOOK EXECUTION: ${FNB_THORIUM_ACTIVATION_RUNBOOK_ID}`, 'Confirmation mismatch');
    requireValue(!process.env['RUNBOOK_DISABLE_FNB_THORIUM_ACTIVATION']
      || process.env['RUNBOOK_DISABLE_FNB_THORIUM_ACTIVATION'] === 'false', 'Thorium activation disabled');
    const parameters = thoriumActivationParametersSchema.parse(parametersInput);
    dependencies.authorize();
    await dependencies.audit('fnb.thorium.activation.started', 'PREFLIGHT');
    const cluster = JSON.parse(dependencies.kube(['get', 'namespace', 'kube-system', '-o', 'json'])) as { metadata: { uid: string } };
    requireValue(cluster.metadata.uid === parameters.expectedClusterUid, 'Cluster identity mismatch');
    const read = () => JSON.parse(dependencies.kube(['-n', namespace, 'get', 'deployment', deploymentName, '-o', 'json'])) as unknown;
    const original = read();
    const plan = buildFnbThoriumActivation(original, parameters, correlationId);
    const parts = deploymentParts(original);
    enabled(parts.env);
    const url = preflightUrl(parts.env);
    await dependencies.preflight(url);
    const evidenceParameters = { ...parameters, expectedImage: parameters.image };
    verifyExecutorConfigurationEvidence(original, evidenceParameters, dependencies.kube);
    if (plan.deploymentPatch.every(operation => operation.op === 'test')) {
      await dependencies.audit('fnb.thorium.activation.completed', 'NO_OP');
      return { status: 'COMPLETED', paymentSubmitted: false, correlationId, mode: 'NO_OP' };
    }
    const patch = (operations: unknown, dryRun = false) => dependencies.kube([
      '-n', namespace, 'patch', 'deployment', deploymentName, '--type=json', '--patch-file=/dev/stdin',
      ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json',
    ], JSON.stringify(operations));
    patch(plan.deploymentPatch, true);
    const job = buildThoriumActivationJob(original, parametersInput, envelope, correlationId);
    if (detached) dependencies.kube(['-n', namespace, 'create', '-f', '-', '--dry-run=server', '-o', 'name'], JSON.stringify(job));
    if (!parameters.execute) {
      await dependencies.audit('fnb.thorium.activation.completed', 'DRY_RUN');
      return { status: 'COMPLETED', paymentSubmitted: false, correlationId, mode: 'DRY_RUN', plan };
    }
    if (detached) {
      dependencies.authorize();
      await dependencies.preflight(url);
      attempted = true;
      dependencies.kube(['-n', namespace, 'create', '-f', '-', '-o', 'name'], JSON.stringify(job));
      await dependencies.audit('fnb.thorium.activation.queued', 'ACCEPTED');
      return { status: 'ACCEPTED', paymentSubmitted: false, correlationId, jobName: job.metadata.name };
    }
    const desired = deploymentParts(JSON.parse(JSON.stringify(original)));
    for (const flag of [{ name: 'RUNBOOK_DISABLE_FNB_THORIUM_EFT', value: 'false' },
      { name: 'FNB_THORIUM_ALLOW_SEND', value: 'true' }]) {
      const index = desired.env.findIndex(entry => entry['name'] === flag.name);
      if (index < 0) desired.env.push(flag); else desired.env[index] = flag;
    }
    desired.container['env'] = desired.env;
    desired.containers[desired.index] = desired.container;
    desired.pod['containers'] = desired.containers;
    desired.template['spec'] = desired.pod;
    desired.deployment.spec['template'] = desired.template;
    const verifyRollout = async (spec: Record<string, unknown>) => {
      dependencies.kube(['-n', namespace, 'rollout', 'status', `deployment/${deploymentName}`, '--timeout=300s']);
      const current = read();
      const { deployment } = deploymentParts(current);
      requireValue(isDeepStrictEqual(deployment.spec, spec), 'Post-change spec mismatch');
      buildFnbThoriumActivation(current, { ...parameters, expectedResourceVersion: deployment.metadata['resourceVersion'] }, correlationId);
      await dependencies.preflight(url);
    };
    dependencies.authorize();
    await dependencies.preflight(url);
    verifyExecutorConfigurationEvidence(read(), evidenceParameters, dependencies.kube);
    dependencies.authorize();
    attempted = true;
    try {
      patch(plan.deploymentPatch);
      await verifyRollout(desired.deployment.spec);
    } catch {
      const current = deploymentParts(read()).deployment;
      requireValue(current.metadata['uid'] === parameters.expectedDeploymentUid, 'Recovery identity changed');
      if (isDeepStrictEqual(current.spec, desired.deployment.spec)) {
        patch([{ op: 'test', path: '/metadata/uid', value: parameters.expectedDeploymentUid },
          { op: 'test', path: '/metadata/resourceVersion', value: current.metadata['resourceVersion'] },
          { op: 'test', path: '/spec', value: desired.deployment.spec },
          { op: 'replace', path: `/spec/template/spec/containers/${parts.index}/env`, value: parts.env }]);
        await verifyRollout(parts.deployment.spec);
        recovered = true;
      }
      throw new Error('Activation did not complete; retain claims and inspect before retry');
    }
    await dependencies.audit('fnb.thorium.activation.completed', 'COMPLETED');
    return { status: 'COMPLETED', paymentSubmitted: false, correlationId, mode: 'EXECUTE' };
  } catch {
    await dependencies.audit('fnb.thorium.activation.failed', attempted ? 'MUTATION_REQUIRES_INSPECTION' : 'PREFLIGHT_FAILED');
    throw new Error(recovered ? 'Thorium activation failed; configuration rollback verified'
      : 'Thorium activation failed; inspect correlated audit before retry; raw details withheld');
  }
}

async function main() {
  const correlationId = z.string().uuid().parse(process.env['THORIUM_ACTIVATION_CORRELATION']);
  const parameters = record.parse(JSON.parse(process.env['THORIUM_ACTIVATION_PARAMETERS'] ?? ''));
  const envelope = JSON.parse(process.env['THORIUM_ACTIVATION_APPROVAL'] ?? '') as ApprovalEnvelope;
  const busNamespace = z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/).parse(process.env['SERVICE_BUS_NAMESPACE_FQDN']);
  const webhook = z.string().url().startsWith('https://').parse(process.env['TEAMS_WEBHOOK_URL']);
  const bus = new ServiceBusClient(busNamespace, new DefaultAzureCredential());
  const sender = bus.createSender('korenet-infrastructure-errors');
  try {
    await dispatchThoriumActivation(correlationId, `CONFIRM RUNBOOK EXECUTION: ${FNB_THORIUM_ACTIVATION_RUNBOOK_ID}`,
      parameters, envelope, { kube: executorDnsKube, preflight: executorDnsPreflight,
        authorize: () => verifyExecutorConfigurationHandoff(FNB_THORIUM_ACTIVATION_RUNBOOK_ID, envelope,
          parameters, correlationId, loadTrustedAuthoritiesFromEnv()),
        audit: async (eventType, status) => {
          const event = { source: 'fnb-thorium-activation', eventType, status, correlationId, causationId: correlationId,
            timestampUtc: new Date().toISOString(), severity: 'HIGH', paymentSubmitted: false };
          process.stderr.write(`${JSON.stringify(event)}\n`);
          const outcomes = await Promise.allSettled([
            sender.sendMessages({ body: event, correlationId, subject: eventType, contentType: 'application/json' }),
            fetch(webhook, { method: 'POST', redirect: 'error', signal: AbortSignal.timeout(10000),
              headers: { 'content-type': 'application/json' }, body: JSON.stringify({ text: `${eventType}: ${status}; correlationId=${correlationId}` }) })
              .then(response => requireValue(response.ok, 'Teams notification failed')),
          ]);
          requireValue(outcomes.every(outcome => outcome.status === 'fulfilled'), 'Audit delivery failed');
        } }, false);
  } finally {
    await sender.close();
    await bus.close();
  }
}

if (require.main === module) main().catch(() => {
  process.stderr.write(`${JSON.stringify({ source: 'fnb-thorium-activation', eventType: 'fnb.thorium.activation.worker.failed',
    correlationId: process.env['THORIUM_ACTIVATION_CORRELATION'], causationId: process.env['THORIUM_ACTIVATION_CORRELATION'],
    timestampUtc: new Date().toISOString(), severity: 'HIGH', paymentSubmitted: false,
    message: 'Worker or audit delivery failed; inspect retained Job; do not retry blindly' })}\n`);
  process.exitCode = 1;
});
