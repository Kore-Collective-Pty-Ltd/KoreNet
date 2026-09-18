import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { checkPnrPreflight } from './pnrPreflight';

export const EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID = 'RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001';
const namespace = 'korenet-copilot';
const deploymentName = 'mcp-runbook-executor';
const claimName = 'runbook-executor-evidence';
const className = 'runbook-evidence-retain';
const evidenceRoot = '/var/lib/runbook-executor/evidence';
const helpers = ['executor-evidence-import', 'executor-evidence-verify'];
const parametersSchema = z.object({
  execute: z.boolean().default(false),
  expectedClusterUid: z.string().uuid(),
  expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^\d+$/),
  exportCorrelationId: z.string().uuid(),
  bundleSha256: z.string().regex(/^[a-f0-9]{64}$/),
  helperImage: z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/),
  executionQuiesced: z.literal(true),
  recoveryCopyVerified: z.literal(true),
  executionIntentObject: z.object({
    runbookId: z.literal(EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID),
    requestedAction: z.literal('MIGRATE_EXECUTOR_EVIDENCE_VOLUME'),
    movesMoney: z.literal(false), verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const metadata = z.object({ name: z.string(), namespace: z.string().optional(), uid: z.string(), resourceVersion: z.string(),
  deletionTimestamp: z.string().optional(), generation: z.number().optional() }).passthrough();
const resource = z.object({ metadata, spec: z.record(z.unknown()), status: z.record(z.unknown()).optional() }).passthrough();
type Resource = z.infer<typeof resource>;
type Parameters = z.infer<typeof parametersSchema>;
type Result = { status: string; exitCode: number; stdoutTail: string; stderrTail: string };
export type MigrationDependencies = { kube: (args: string[], input?: string) => string; verifier: () => string; preflight: () => void };
const record = z.record(z.unknown());
const records = z.array(record);

export function evidenceMigrationJob(correlationId: string, parameters: Record<string, unknown>): Record<string, unknown> {
  const plan = parametersSchema.parse(parameters);
  z.string().uuid().parse(correlationId);
  const busNamespace = z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/).parse(process.env['SERVICE_BUS_NAMESPACE_FQDN']);
  return {
    apiVersion: 'batch/v1', kind: 'Job', metadata: { name: `evidence-migrate-${correlationId}`, namespace,
      annotations: { 'korenet.cloud/correlation-id': correlationId } },
    spec: { backoffLimit: 0, activeDeadlineSeconds: 1200, template: {
      metadata: { labels: { 'azure.workload.identity/use': 'true' } },
      spec: { serviceAccountName: 'mcp-runbook-executor-sa', automountServiceAccountToken: true, restartPolicy: 'Never',
        securityContext: { runAsNonRoot: true, runAsUser: 1000, runAsGroup: 1000, fsGroup: 1000, seccompProfile: { type: 'RuntimeDefault' } },
        containers: [{ name: 'migration', image: plan.helperImage, imagePullPolicy: 'IfNotPresent',
          command: ['node', '/app/dist/evidenceStorageMigrationRunbook.js'],
          env: [
            { name: 'EVIDENCE_MIGRATION_CORRELATION_ID', value: correlationId },
            { name: 'EVIDENCE_MIGRATION_PARAMETERS', value: JSON.stringify(plan) },
            { name: 'SERVICE_BUS_NAMESPACE_FQDN', value: busNamespace },
            { name: 'PNR_PREFLIGHT_URL', value: 'http://koreops-pnr.korenet.svc.cluster.local:8080' },
            { name: 'PNR_PREFLIGHT_TOKEN', valueFrom: { secretKeyRef: { name: 'pnr-ops-auth', key: 'SENTINEL_BEARER' } } },
            { name: 'TEAMS_WEBHOOK_URL', valueFrom: { secretKeyRef: { name: 'runbook-executor-teams', key: 'TEAMS_WEBHOOK_URL' } } },
          ],
          securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
          resources: { requests: { cpu: '100m', memory: '256Mi' }, limits: { cpu: '500m', memory: '1Gi' } },
          volumeMounts: [{ name: 'tmp', mountPath: '/tmp' }],
        }], volumes: [{ name: 'tmp', emptyDir: {} }],
      },
    } },
  };
}

function requireCondition(value: unknown, reason: string): asserts value {
  if (!value) throw new Error(reason);
}

function ready(deployment: Resource): void {
  const count = z.number().int().positive().parse(deployment.spec['replicas']);
  requireCondition(typeof deployment.metadata.generation === 'number' &&
    Number(deployment.status?.['observedGeneration']) >= deployment.metadata.generation &&
    ['replicas', 'updatedReplicas', 'readyReplicas', 'availableReplicas'].every(key => deployment.status?.[key] === count), 'Executor rollout is not stable');
}

export function evidenceVolumePatch(deployment: Resource, expectedUid: string, expectedVersion: string): unknown[] {
  requireCondition(deployment.metadata.name === deploymentName && deployment.metadata.namespace === namespace &&
    deployment.metadata.uid === expectedUid && deployment.metadata.resourceVersion === expectedVersion && !deployment.metadata.deletionTimestamp,
    'Deployment identity or version changed');
  ready(deployment);
  const template = record.parse(deployment.spec['template']);
  const spec = record.parse(template['spec']);
  const containers = records.parse(spec['containers']);
  const container = containers.find(item => item['name'] === deploymentName);
  requireCondition(container, 'Executor container missing');
  requireCondition(record.parse(container['securityContext'])['readOnlyRootFilesystem'] === true, 'Unexpected root filesystem posture');
  requireCondition(records.parse(container['env']).some(item => item['name'] === 'KORENET_SOVEREIGN_EVIDENCE_DIR' && item['value'] === evidenceRoot), 'Unexpected evidence environment');
  const mounts = records.parse(container['volumeMounts']).filter(item => item['name'] === 'sovereign-evidence');
  requireCondition(mounts.length === 1 && mounts[0]?.['mountPath'] === evidenceRoot && !mounts[0]?.['subPath'] && !mounts[0]?.['subPathExpr'], 'Unexpected evidence mount');
  const volumes = records.parse(spec['volumes']);
  const index = volumes.findIndex(item => item['name'] === 'sovereign-evidence');
  requireCondition(index >= 0 && volumes.filter(item => item['name'] === 'sovereign-evidence').length === 1 &&
    isDeepStrictEqual(volumes[index], { name: 'sovereign-evidence', emptyDir: {} }), 'Evidence is not the expected emptyDir');
  return [
    { op: 'test', path: '/metadata/uid', value: expectedUid },
    { op: 'test', path: '/metadata/resourceVersion', value: expectedVersion },
    { op: 'test', path: '/spec', value: deployment.spec },
    { op: 'replace', path: `/spec/template/spec/volumes/${index}`, value: { name: 'sovereign-evidence', persistentVolumeClaim: { claimName } } },
  ];
}

const defaultDependencies: MigrationDependencies = {
  preflight: () => {
    const code = `const gate = require(${JSON.stringify(resolve(__dirname, 'pnrPreflight.js'))}); gate.checkPnrPreflight({ ...gate.loadPreflightConfigFromEnv(), pnrPreflightDisabled: false }).then(result => process.exit(result.allowed ? 0 : 1)).catch(() => process.exit(1));`;
    const result = spawnSync(process.execPath, ['-e', code], { encoding: 'utf8', timeout: 15_000, maxBuffer: 1024 });
    requireCondition(!result.error && result.status === 0, 'Immediate pre-mutation PNR check refused');
  },
  verifier: () => readFileSync('/app/Scripts/operations/export_executor_evidence.py', 'utf8'),
  kube: (args, input) => {
    const host = process.env['KUBERNETES_SERVICE_HOST'];
    const port = process.env['KUBERNETES_SERVICE_PORT'];
    let connection = ['--context', 'akskoreneet'];
    if (host || port) {
      requireCondition(host && port && readFileSync('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8').trim() === namespace, 'Unexpected executor runtime identity');
      connection = ['--kubeconfig=/dev/null'];
    }
    const result = spawnSync('kubectl', [...connection, ...args], { input, encoding: 'utf8', timeout: 360_000, maxBuffer: 4 * 1024 * 1024 });
    requireCondition(!result.error && result.status === 0, 'Kubernetes operation failed; raw output withheld');
    return String(result.stdout ?? '');
  },
};

export function dispatchEvidenceStorageMigrationRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies = defaultDependencies,
  detached = dependencies === defaultDependencies,
): Result {
  let attempted = false;
  const summary = { correlationId, runbookId, namespace, deployment: deploymentName };
  try {
    const plan: Parameters = parametersSchema.parse(parameters);
    requireCondition(runbookId === EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID && z.string().uuid().safeParse(correlationId).success, 'Invalid migration identity');
    requireCondition(!plan.execute || confirmationPhrase === `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, 'Confirmation mismatch');
    const read = (kind: string, name: string, scoped = true) => resource.parse(JSON.parse(dependencies.kube([
      ...(scoped ? ['-n', namespace] : []), 'get', kind, name, '-o', 'json',
    ])));
    const cluster = JSON.parse(dependencies.kube(['get', 'namespace', 'kube-system', '-o', 'json'])) as unknown;
    requireCondition(z.object({ metadata }).parse(cluster).metadata.uid === plan.expectedClusterUid, 'Cluster identity mismatch');
    const checkStorage = () => {
      const claim = read('pvc', claimName);
      requireCondition(claim.metadata.namespace === namespace && !claim.metadata.deletionTimestamp && claim.status?.['phase'] === 'Bound' &&
        claim.spec['storageClassName'] === className && isDeepStrictEqual(claim.spec['accessModes'], ['ReadWriteMany']) &&
        (claim.spec['volumeMode'] ?? 'Filesystem') === 'Filesystem', 'PVC is not the retained shared claim');
      const pv = read('pv', z.string().min(1).parse(claim.spec['volumeName']), false);
      const reference = record.parse(pv.spec['claimRef']);
      requireCondition(!pv.metadata.deletionTimestamp && pv.status?.['phase'] === 'Bound' && reference['uid'] === claim.metadata.uid &&
        reference['name'] === claimName && reference['namespace'] === namespace && pv.spec['persistentVolumeReclaimPolicy'] === 'Retain' &&
        pv.spec['storageClassName'] === className &&
        isDeepStrictEqual(pv.spec['accessModes'], ['ReadWriteMany']) && record.parse(pv.spec['csi'])['driver'] === 'file.csi.azure.com', 'PV identity or retention mismatch');
      const storage = z.object({ provisioner: z.literal('file.csi.azure.com'), reclaimPolicy: z.literal('Retain') }).parse(
        JSON.parse(dependencies.kube(['get', 'storageclass', className, '-o', 'json'])));
      return { claim, pv, storage };
    };
    const storage = checkStorage();
    const deployment = read('deployment', deploymentName);
    requireCondition(records.parse(record.parse(record.parse(deployment.spec['template'])['spec'])['containers']).some(
      container => container['name'] === deploymentName && container['image'] === plan.helperImage), 'Worker image must match current reviewed executor image');
    const patch = evidenceVolumePatch(deployment, plan.expectedDeploymentUid, plan.expectedResourceVersion);
    const verifier = dependencies.verifier();
    const helperPods = helpers.map(name => read('pod', name));
    const verifyHelperEvidence = (pod: Resource): void => {
      const checkIdentity = () => {
        const current = read('pod', pod.metadata.name);
        requireCondition(current.metadata.uid === pod.metadata.uid && isDeepStrictEqual(current.spec, pod.spec) &&
          !current.metadata.deletionTimestamp && current.status?.['phase'] === 'Running', 'Helper changed during evidence verification');
      };
      checkIdentity();
      z.object({ sha256: z.literal(plan.bundleSha256), sourceDeploymentUid: z.literal(plan.expectedDeploymentUid), correlationId: z.literal(plan.exportCorrelationId) }).parse(JSON.parse(
        dependencies.kube(['-n', namespace, 'exec', pod.metadata.name, '-c', 'evidence', '--', 'python3', '-c', verifier,
          'verify-mounted', '--bundle', '/tmp/executor-evidence.json', '--sha256', plan.bundleSha256])));
      checkIdentity();
    };
    const nodes: string[] = [];
    for (const pod of helperPods) {
      requireCondition(!pod.metadata.deletionTimestamp && pod.metadata.namespace === namespace && pod.status?.['phase'] === 'Running' && pod.spec['automountServiceAccountToken'] === false, 'Helper is not isolated and running');
      const containers = records.parse(pod.spec['containers']);
      requireCondition(containers.length === 1 && containers[0]?.['name'] === 'evidence' && containers[0]?.['image'] === plan.helperImage &&
        record.parse(containers[0]?.['securityContext'])['readOnlyRootFilesystem'] === true &&
        record.parse(pod.spec['securityContext'])['runAsUser'] === 1000, 'Helper image or identity mismatch');
      requireCondition(records.parse(pod.spec['volumes']).some(volume => volume['name'] === 'evidence' &&
        isDeepStrictEqual(volume['persistentVolumeClaim'], { claimName })), 'Helper does not mount approved claim');
      requireCondition(records.parse(containers[0]?.['volumeMounts']).some(mount => isDeepStrictEqual(mount, { name: 'evidence', mountPath: evidenceRoot })), 'Helper mount mismatch');
      nodes.push(z.string().min(1).parse(pod.spec['nodeName']));
      verifyHelperEvidence(pod);
    }
    requireCondition(new Set(nodes).size === 2, 'Helper pods must run on different nodes');
    const patchArgs = ['-n', namespace, 'patch', 'deployment', deploymentName, '--type=json', '--patch', JSON.stringify(patch)];
    dependencies.kube([...patchArgs, '--dry-run=server', '-o', 'name']);
    if (!plan.execute) return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'DRY_RUN', migrated: false }), stderrTail: '' };
    if (detached) {
      const job = evidenceMigrationJob(correlationId, parameters);
      dependencies.kube(['-n', namespace, 'create', '-f', '-', '--dry-run=server', '-o', 'name'], JSON.stringify(job));
      dependencies.kube(['-n', namespace, 'create', '-f', '-', '-o', 'name'], JSON.stringify(job));
      return { status: 'ACCEPTED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, migrated: false,
        jobName: `evidence-migrate-${correlationId}`, message: 'Detached migration queued; verify Job result before claiming completion' }), stderrTail: '' };
    }
    requireCondition(isDeepStrictEqual(checkStorage(), storage), 'Storage changed during verification');
    for (const pod of helperPods) {
      verifyHelperEvidence(pod);
    }
    dependencies.preflight();
    attempted = true;
    dependencies.kube([...patchArgs, '-o', 'name']);
    dependencies.kube(['-n', namespace, 'rollout', 'status', `deployment/${deploymentName}`, '--timeout=300s']);
    const updated = read('deployment', deploymentName);
    ready(updated);
    const expectedSpec = JSON.parse(JSON.stringify(deployment.spec)) as Record<string, unknown>;
    const expectedPodSpec = record.parse(record.parse(expectedSpec['template'])['spec']);
    expectedPodSpec['volumes'] = records.parse(expectedPodSpec['volumes']).map(volume => volume['name'] === 'sovereign-evidence' ? { name: 'sovereign-evidence', persistentVolumeClaim: { claimName } } : volume);
    (expectedSpec['template'] as Record<string, unknown>)['spec'] = expectedPodSpec;
    requireCondition(updated.metadata.uid === plan.expectedDeploymentUid && isDeepStrictEqual(updated.spec, expectedSpec), 'Post-rollout deployment differs from approved volume-only change');
    requireCondition(isDeepStrictEqual(checkStorage(), storage), 'Storage changed during rollout');
    for (const pod of helperPods) verifyHelperEvidence(pod);
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'EXECUTE', migrated: true, bundleSha256: plan.bundleSha256 }), stderrTail: '' };
  } catch {
    return { status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ ...summary, attempted }), stderrTail: attempted
      ? 'Migration completion unverified; retain PVC and recovery exports, inspect live state, never roll back to emptyDir'
      : 'Migration preflight failed; no deployment mutation attempted; raw evidence withheld' };
  }
}

export async function runEvidenceMigrationWorker(): Promise<void> {
  const correlationId = z.string().uuid().parse(process.env['EVIDENCE_MIGRATION_CORRELATION_ID']);
  const parameters = parametersSchema.parse(JSON.parse(process.env['EVIDENCE_MIGRATION_PARAMETERS'] ?? ''));
  const busNamespace = z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/).parse(process.env['SERVICE_BUS_NAMESPACE_FQDN']);
  const webhook = z.string().url().parse(process.env['TEAMS_WEBHOOK_URL']);
  requireCondition(webhook.startsWith('https://'), 'HTTPS Teams webhook required');
  const bus = new ServiceBusClient(busNamespace, new DefaultAzureCredential());
  const sender = bus.createSender('korenet-infrastructure-errors');
  const emit = async (eventType: string, status: string) => {
    const event = { eventType, status, correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
      source: 'executor-evidence-migration-worker', severity: 'HIGH', runbookId: EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID };
    process.stdout.write(`${JSON.stringify(event)}\n`);
    await sender.sendMessages({ body: event, contentType: 'application/json', correlationId, subject: eventType });
    const response = await fetch(webhook, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: `${eventType}: ${status}; correlationId=${correlationId}` }), signal: AbortSignal.timeout(10_000), redirect: 'error' });
    requireCondition(response.ok, 'Teams notification failed');
  };
  try {
    await emit('executor.evidence.migration.started', 'PREFLIGHT');
    const decision = await checkPnrPreflight({ pnrPreflightUrl: process.env['PNR_PREFLIGHT_URL'], pnrPreflightToken: process.env['PNR_PREFLIGHT_TOKEN'], pnrPreflightDisabled: false });
    requireCondition(decision.allowed, 'Worker PNR preflight refused');
    const result = dispatchEvidenceStorageMigrationRunbook(correlationId,
      `CONFIRM RUNBOOK EXECUTION: ${EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID}`, EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID, parameters, defaultDependencies, false);
    process.stdout.write(`${JSON.stringify({ correlationId, result })}\n`);
    requireCondition(result.status === 'COMPLETED', 'Worker migration failed; retain evidence and inspect live state');
    await emit('executor.evidence.migration.completed', 'COMPLETED');
  } catch {
    process.exitCode = 1;
    await emit('executor.evidence.migration.failed', 'FAILED_REQUIRES_INSPECTION');
  } finally {
    await sender.close();
    await bus.close();
  }
}

if (require.main === module) {
  runEvidenceMigrationWorker().catch(() => {
    process.stderr.write(`${JSON.stringify({ eventType: 'executor.evidence.migration.worker.failure', severity: 'HIGH',
      correlationId: process.env['EVIDENCE_MIGRATION_CORRELATION_ID'], message: 'Worker or audit delivery failed; inspect Job and retain all storage' })}\n`);
    process.exitCode = 1;
  });
}