import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';
import { spawn } from 'node:child_process';
import { timingSafeEqual } from 'node:crypto';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { isIP } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { prepareApiRedisAliases, RedisAliasPatch } from './apiRedisAliasPlan';

export const API_REDIS_ALIAS_RUNBOOK_ID = 'RB-API-REDIS-ALIAS-RECONCILE-001';
const tenant = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const deploymentName = 'korenet-korenet-api';
const parametersSchema = z.object({
  tenantId: z.literal(tenant),
  expectedClusterUid: z.string().uuid(), expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^\d+$/), expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
  expectedImage: z.string().regex(/^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(API_REDIS_ALIAS_RUNBOOK_ID), requestedAction: z.literal('RECONCILE_API_REDIS_ALIASES'),
    movesMoney: z.literal(false), rotateSecrets: z.literal(false),
  }).strict(),
}).strict();
const record = z.record(z.unknown());
export type RedisRunbookIo = {
  kube(args: string[], input?: string, timeout?: number): Promise<string>;
  canonical(): Promise<{ value: string; version: string }>;
  verify(value: string): Promise<void>;
  publicHealth(): Promise<void>;
  preflight(): Promise<void>;
  audit(event: string, detail: Record<string, unknown>): Promise<void>;
};

class RedisProcessError extends Error {
  constructor(
    readonly reason: 'PROCESS_START_FAILED' | 'PROCESS_INPUT_FAILED' | 'PROCESS_OUTPUT_LIMIT' | 'PROCESS_EXIT_FAILED',
    readonly exitCode: number | null = null,
  ) {
    super(reason);
  }
}

/** The verifier reports only these categories; the connection string itself is never emitted. */
const REDIS_VERIFIER_CATEGORIES = new Map<number, string>([
  [2, 'REDIS_INPUT_REJECTED'],
  [3, 'REDIS_CONFIG_REJECTED'],
  [4, 'REDIS_AUTH_FAILED'],
  [5, 'REDIS_CONNECT_FAILED'],
  [6, 'REDIS_TIMEOUT'],
]);

async function processResult(command: string, args: string[], input = '', timeout = 25000): Promise<string> {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: ['pipe', 'pipe', 'pipe'], timeout, windowsHide: true });
    const chunks: Buffer[] = [];
    let size = 0;
    let exceeded = false;
    child.stdout.on('data', (chunk: Buffer) => {
      size += chunk.length;
      if (size > 4 * 1024 * 1024) { exceeded = true; child.kill(); }
      else chunks.push(chunk);
    });
    child.stderr.resume();
    child.stdin.on('error', () => { child.kill(); reject(new RedisProcessError('PROCESS_INPUT_FAILED')); });
    child.on('error', () => reject(new RedisProcessError('PROCESS_START_FAILED')));
    child.on('close', code => {
      if (exceeded) reject(new RedisProcessError('PROCESS_OUTPUT_LIMIT'));
      else if (code !== 0) reject(new RedisProcessError('PROCESS_EXIT_FAILED', code));
      else resolve(Buffer.concat(chunks).toString('utf8'));
    });
    child.stdin.end(input);
  });
}

export function redisKubeConfiguration(environment: NodeJS.ProcessEnv, namespace: string) {
  const host = environment['KUBERNETES_SERVICE_HOST'];
  const port = environment['KUBERNETES_SERVICE_PORT'];
  if (!host || !isIP(host) || !port || !/^\d+$/.test(port) || Number(port) < 1 || Number(port) > 65535 ||
      namespace.trim() !== 'korenet-copilot') throw new Error('Invalid Redis executor Kubernetes identity');
  const root = '/var/run/secrets/kubernetes.io/serviceaccount';
  return {
    apiVersion: 'v1', kind: 'Config',
    clusters: [{ name: 'executor', cluster: {
      server: `https://${isIP(host) === 6 ? `[${host}]` : host}:${port}`,
      'certificate-authority': `${root}/ca.crt`,
    } }],
    users: [{ name: 'executor', user: { tokenFile: `${root}/token` } }],
    contexts: [{ name: 'executor', context: { cluster: 'executor', user: 'executor', namespace: 'korenet-copilot' } }],
    'current-context': 'executor',
  };
}

export const apiRedisKube: RedisRunbookIo['kube'] = async (args, input, timeout) => {
  if (!process.env['KUBERNETES_SERVICE_HOST'] && !process.env['KUBERNETES_SERVICE_PORT']) {
    return processResult('kubectl', ['--context', 'akskoreneet', '--request-timeout=20s', ...args], input, timeout);
  }
  const configuration = redisKubeConfiguration(process.env,
    await readFile('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8'));
  const directory = await mkdtemp(join(tmpdir(), 'redis-kube-'));
  try {
    const filename = join(directory, 'config.json');
    await writeFile(filename, JSON.stringify(configuration), { mode: 0o600, flag: 'wx' });
    return await processResult('kubectl', ['--kubeconfig', filename, '--request-timeout=20s', ...args], input, timeout);
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
};

export async function readCanonicalRedis(): Promise<{ value: string; version: string }> {
  const client = new SecretClient('https://koreconfigsa.vault.azure.net', new DefaultAzureCredential(),
    { retryOptions: { maxRetries: 0 } });
  const secret = await client.getSecret('Redis-ConnectionString', { abortSignal: AbortSignal.timeout(15000) });
  if (secret.properties.enabled === false || !secret.value || !secret.properties.version ||
      (secret.properties.expiresOn && secret.properties.expiresOn.getTime() <= Date.now()) ||
      (secret.properties.notBefore && secret.properties.notBefore.getTime() > Date.now())) {
    throw new Error('Canonical Redis source unavailable');
  }
  return { value: secret.value, version: secret.properties.version };
}

export async function verifyCanonicalRedis(value: string): Promise<void> {
  let output: string;
  try {
    output = await processResult('/app/redis-verifier/RedisVerifier', [], value, 20000);
  } catch (error: unknown) {
    const category = error instanceof RedisProcessError && error.exitCode !== null
      ? REDIS_VERIFIER_CATEGORIES.get(error.exitCode)
      : undefined;
    throw category ? new Error(`Canonical Redis verification failed: ${category}`) : error;
  }
  if (output.trim() !== 'REDIS_VERIFIED') {
    throw new Error('Canonical Redis verification failed');
  }
}

function assertHealth(raw: string): void {
  const report = record.parse(JSON.parse(raw));
  if (report.status !== 'Healthy' || record.parse(record.parse(report.entries).redis).status !== 'Healthy') {
    throw new Error('Redis aggregate health failed');
  }
}

export async function verifyPublicRedisHealth(): Promise<void> {
  const response = await fetch('https://api.korenet.cloud/health', { redirect: 'manual', signal: AbortSignal.timeout(10000) });
  if (!response.ok || !response.body) throw new Error('Public Redis health failed');
  const reader = response.body.getReader();
  let size = 0;
  const chunks: Uint8Array[] = [];
  try {
    for (;;) {
      const next = await reader.read();
      if (next.done) break;
      size += next.value.length;
      if (size > 65536) throw new Error('Public health response too large');
      chunks.push(next.value);
    }
    assertHealth(Buffer.concat(chunks).toString('utf8'));
  } finally { await reader.cancel(); }
}

export async function dispatchApiRedisAliases(
  correlationId: string, confirmationPhrase: string, parameters: unknown, configuredTenant: string, io: RedisRunbookIo,
) {
  const parsed = parametersSchema.safeParse(parameters);
  const result = (status: 'COMPLETED' | 'FAILED', detail: Record<string, unknown>) => ({
    status, exitCode: status === 'COMPLETED' ? 0 : 1,
    stdoutTail: JSON.stringify({ correlationId, runbookId: API_REDIS_ALIAS_RUNBOOK_ID, ...detail }),
    stderrTail: status === 'COMPLETED' ? '' :
      `Redis reconciliation failed at stage ${String(detail.stage)}; mutationAttempted=${detail.mutationAttempted === true}; rollback=${String(detail.rollback ?? 'NOT_REQUIRED')}${detail.reason ? `; reason=${String(detail.reason)}` : ''}`,
  });
  const emit = (event: string, detail: Record<string, unknown>) => io.audit(event, {
    ...detail, correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
    eventType: event, runbookId: API_REDIS_ALIAS_RUNBOOK_ID,
  });
  if (!parsed.success || !z.string().uuid().safeParse(correlationId).success || configuredTenant !== tenant ||
      confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${API_REDIS_ALIAS_RUNBOOK_ID}`) {
    await emit('REDIS_RECONCILIATION_REJECTED', { stage: 'parameters' });
    return result('FAILED', { stage: 'parameters', mutated: false });
  }
  const parametersValue = parsed.data;
  const { execute, tenantId, executionIntentObject, ...snapshotRequest } = parametersValue;
  const readDeployment = async () => JSON.parse(await io.kube(['-n', 'default', 'get', 'deployment', deploymentName, '-o', 'json']));
  const readCluster = async () => {
    const namespace = record.parse(JSON.parse(await io.kube(['get', 'namespace', 'kube-system', '-o', 'json'])));
    return z.string().uuid().parse(record.parse(namespace.metadata).uid);
  };
  const readProjection = async () => {
    const secret = record.parse(JSON.parse(await io.kube(['-n', 'default', 'get', 'secret', 'korenet-secrets', '-o', 'json'])));
    const metadata = record.parse(secret.metadata);
    if (secret.kind !== 'Secret' || metadata.name !== 'korenet-secrets' || metadata.namespace !== 'default') {
      throw new Error('Unexpected projected Secret');
    }
    const encoded = z.string().min(1).max(24000).parse(record.parse(secret.data).REDIS_CONNECTION_STRING);
    const bytes = Buffer.from(encoded, 'base64');
    if (bytes.toString('base64') !== encoded || bytes.length === 0) throw new Error('Invalid projection encoding');
    return { bytes, uid: z.string().uuid().parse(metadata.uid), version: z.string().min(1).parse(metadata.resourceVersion) };
  };
  const patch = async (operations: RedisAliasPatch[], dryRun = false) => io.kube([
    '-n', 'default', 'patch', 'deployment', deploymentName, '--type=json', '--patch-file=/dev/stdin',
    ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name',
  ], JSON.stringify(operations));
  const wait = async () => io.kube(['-n', 'default', 'rollout', 'status', `deployment/${deploymentName}`, '--timeout=300s'], undefined, 320000);
  let stage = 'preflight';
  let attempted = false;
  let prepared: ReturnType<typeof prepareApiRedisAliases> | undefined;
  let rollback = 'NOT_REQUIRED';
  let original: unknown;
  const health = async (current: unknown) => {
    const document = record.parse(current);
    const spec = record.parse(document.spec);
    const desired = z.number().int().positive().parse(spec.replicas);
    const metadata = record.parse(document.metadata);
    const status = record.parse(document.status);
    if (status.observedGeneration !== metadata.generation ||
        !['replicas', 'readyReplicas', 'updatedReplicas', 'availableReplicas'].every(key => status[key] === desired)) {
      throw new Error('Redis rollout not stable');
    }
    const replicas = record.parse(JSON.parse(await io.kube(['-n', 'default', 'get', 'replicasets', '-o', 'json'])));
    const owned = z.array(record).parse(replicas.items).filter(item => {
      const owner = record.parse(item.metadata);
      return Array.isArray(owner.ownerReferences) && owner.ownerReferences.some(ref => ref.uid === metadata.uid && ref.controller === true);
    }).map(item => record.parse(item.metadata).uid);
    const pods = record.parse(JSON.parse(await io.kube(['-n', 'default', 'get', 'pods', '-o', 'json'])));
    const backing = z.array(record).parse(pods.items).filter(item => {
      const pod = record.parse(item.metadata);
      return !pod.deletionTimestamp && Array.isArray(pod.ownerReferences) &&
        pod.ownerReferences.some(ref => owned.includes(ref.uid) && ref.controller === true);
    });
    if (backing.length !== desired) throw new Error('API pod coverage mismatch');
    for (const pod of backing) {
      const podMetadata = record.parse(pod.metadata);
      const name = z.string().regex(/^[a-z0-9][a-z0-9.-]+$/).parse(podMetadata.name);
      if (!z.array(record).parse(record.parse(pod.status).conditions).some(condition => condition.type === 'Ready' && condition.status === 'True')) {
        throw new Error('API pod not ready');
      }
      assertHealth(await io.kube(['get', '--raw', `/api/v1/namespaces/default/pods/${name}:8080/proxy/health`]));
    }
    assertHealth(await io.kube(['get', '--raw', '/api/v1/namespaces/default/services/korenet-api:8080/proxy/health']));
    await io.publicHealth();
  };
  try {
    await io.preflight();
    stage = 'snapshot-deployment-read';
    original = await readDeployment();
    stage = 'snapshot-cluster-read';
    const clusterUid = await readCluster();
    stage = 'snapshot-validation';
    prepared = prepareApiRedisAliases({ ...snapshotRequest, correlationId }, clusterUid, original);
    stage = 'source';
    const source = await io.canonical();
    if (!source.version || Buffer.byteLength(source.value) > 16384 || !source.value) throw new Error('Invalid canonical source');
    const projection = await readProjection();
    const sourceBytes = Buffer.from(source.value);
    if (sourceBytes.length !== projection.bytes.length || !timingSafeEqual(sourceBytes, projection.bytes)) {
      throw new Error('Canonical projection mismatch');
    }
    stage = 'authentication';
    await io.verify(source.value);
    stage = 'baseline-health';
    await health(original);
    if (!prepared.patch.length) {
      await emit('REDIS_RECONCILIATION_NOOP', { sourceVerified: true });
      return result('COMPLETED', { mode: 'NOOP', sourceVerified: true, mutated: false });
    }
    stage = 'server-dry-run';
    await patch(prepared.patch, true);
    if (!execute) {
      await emit('REDIS_RECONCILIATION_DRY_RUN', { sourceVerified: true });
      return result('COMPLETED', { mode: 'DRY_RUN', sourceVerified: true, mutated: false });
    }
    stage = 'before-apply';
    await io.preflight();
    if (await readCluster() !== snapshotRequest.expectedClusterUid) throw new Error('Cluster changed');
    const refreshedSource = await io.canonical();
    const refreshedProjection = await readProjection();
    if (source.version !== refreshedSource.version || source.value !== refreshedSource.value ||
        projection.uid !== refreshedProjection.uid || projection.version !== refreshedProjection.version ||
        !projection.bytes.equals(refreshedProjection.bytes)) throw new Error('Redis source changed');
    await emit('REDIS_RECONCILIATION_APPLYING', { sourceVerified: true });
    attempted = true;
    await patch(prepared.patch);
    stage = 'rollout';
    await wait();
    const current = await readDeployment();
    if (!prepared.prepareRollback(await readCluster(), current).length) throw new Error('Alias patch not retained');
    stage = 'post-health';
    await health(current);
    const finalProjection = await readProjection();
    const finalSource = await io.canonical();
    if (finalProjection.uid !== projection.uid || finalProjection.version !== projection.version ||
      !finalProjection.bytes.equals(projection.bytes) || finalSource.version !== source.version ||
      finalSource.value !== source.value) throw new Error('Canonical source changed during rollout');
    if (!prepared.prepareRollback(await readCluster(), await readDeployment()).length) throw new Error('Aliases changed during health verification');
    await emit('REDIS_RECONCILIATION_COMPLETED', { sourceVerified: true, perPodHealthVerified: true });
    return result('COMPLETED', { mode: 'EXECUTE', mutated: true, perPodHealthVerified: true });
  } catch (error) {
    const reason = error instanceof RedisProcessError ? error.reason : undefined;
    if (attempted && prepared) {
      rollback = 'FAILED_OR_REFUSED';
      try {
        await io.preflight();
        const operations = prepared.prepareRollback(await readCluster(), await readDeployment());
        if (operations.length) { await patch(operations); await wait(); }
        const restored = await readDeployment();
        if (!isDeepStrictEqual(record.parse(restored).spec, record.parse(original).spec)) throw new Error('Rollback not retained');
        await health(restored);
        rollback = 'VERIFIED';
      } catch { rollback = 'FAILED_OR_REFUSED'; }
    }
    await emit('REDIS_RECONCILIATION_FAILED', { stage, mutationAttempted: attempted, rollback, ...(reason ? { reason } : {}) });
    return result('FAILED', { stage, mutationAttempted: attempted, rollback, ...(reason ? { reason } : {}) });
  }
}
