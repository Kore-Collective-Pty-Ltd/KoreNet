import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

export function redisSpecSha256(spec: Record<string, unknown>): string {
  const validate = (value: unknown): void => {
    if (value === null || typeof value === 'string' || typeof value === 'boolean' ||
        (typeof value === 'number' && Number.isFinite(value))) return;
    if (Array.isArray(value)) { value.forEach(validate); return; }
    if (typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype) {
      Object.values(value).forEach(validate);
      return;
    }
    throw new Error('Snapshot must contain only JSON values');
  };
  validate(spec);
  return hashApprovalParameters(spec);
}

const deploymentName = 'korenet-korenet-api';
const aliases = ['REDIS_CONNECTION_STRING', 'ConnectionStrings__Redis', 'Redis__ConnectionString'];
const normalize = (name: string) => name.replace(/__/g, ':').toLowerCase();
const normalizedAliases = new Set(aliases.map(normalize));
const copyJson = <Value>(value: Value): Value => JSON.parse(JSON.stringify(value)) as Value;
const record = z.record(z.unknown());
const requestSchema = z.object({
  correlationId: z.string().uuid(),
  expectedClusterUid: z.string().uuid(),
  expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^\d+$/),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
  expectedImage: z.string().regex(/^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/),
}).strict();
const deploymentSchema = z.object({
  apiVersion: z.literal('apps/v1'), kind: z.literal('Deployment'),
  metadata: z.object({
    name: z.literal(deploymentName), namespace: z.literal('default'),
    uid: z.string().uuid(), resourceVersion: z.string().regex(/^\d+$/),
    generation: z.number().int().positive(), deletionTimestamp: z.string().nullish(),
  }).passthrough(),
  spec: record, status: record,
}).passthrough();
const referenceSchema = z.object({
  name: z.string(),
  valueFrom: z.object({
    secretKeyRef: z.object({
      name: z.string().min(1), key: z.string().min(1), optional: z.boolean().optional(),
    }).strict(),
  }).strict(),
}).strict();

export type RedisAliasPatch = { op: 'test' | 'replace'; path: string; value: unknown };

export function prepareApiRedisAliases(request: unknown, observedClusterUid: string, observedDeployment: unknown) {
  const parsed = requestSchema.safeParse(request);
  const snapshot = deploymentSchema.safeParse(observedDeployment);
  if (!parsed.success || !snapshot.success) throw new Error('Invalid Redis alias planning input');
  const plan = parsed.data;
  const deployment = snapshot.data;
  if (observedClusterUid !== plan.expectedClusterUid) throw new Error('Cluster identity changed');
  if (deployment.metadata.uid !== plan.expectedDeploymentUid ||
      deployment.metadata.resourceVersion !== plan.expectedResourceVersion || deployment.metadata.deletionTimestamp) {
    throw new Error('Deployment identity or version changed');
  }
  if (redisSpecSha256(deployment.spec) !== plan.expectedSpecSha256) throw new Error('Deployment spec changed');
  if (deployment.spec.paused !== undefined && deployment.spec.paused !== false) throw new Error('Deployment paused');
  const replicas = z.number().int().positive().parse(deployment.spec.replicas);
  if (deployment.status.observedGeneration !== deployment.metadata.generation ||
      !['replicas', 'updatedReplicas', 'readyReplicas', 'availableReplicas'].every(key => deployment.status[key] === replicas) ||
      (deployment.status.unavailableReplicas !== undefined && deployment.status.unavailableReplicas !== 0)) {
    throw new Error('API rollout is not stable');
  }
  const podSpec = record.parse(record.parse(deployment.spec.template).spec);
  const containers = z.array(record).parse(podSpec.containers);
  const matches = containers.map((container, index) => ({ container, index }))
    .filter(item => item.container.name === deploymentName);
  if (matches.length !== 1) throw new Error('Expected exactly one API container');
  const { container, index } = matches[0]!;
  if (container.image !== plan.expectedImage) throw new Error('API image changed');
  const environment = z.array(record).parse(container.env);
  const originalEnvironment = copyJson(environment);
  const names = environment.map(entry => z.string().min(1).parse(entry.name));
  const redisEntries = environment.filter((entry, entryIndex) => normalizedAliases.has(normalize(names[entryIndex]!)));
  if (new Set(redisEntries.map(entry => normalize(String(entry.name)))).size !== 3) {
    throw new Error('Expected all three Redis configuration keys');
  }
  for (const entry of redisEntries) {
    const source = referenceSchema.safeParse(entry);
    if (!source.success) throw new Error('Redis alias must contain only a Secret reference');
    const ref = source.data.valueFrom.secretKeyRef;
    const known = (ref.name === 'koreconfigsa' && ref.key === 'REDIS_CONNECTION_STRING') ||
      (ref.name === 'korenet-secrets' && ['REDIS_CONNECTION_STRING', 'redis-connection-string', 'ConnectionStrings__Redis'].includes(ref.key));
    if (!known) throw new Error('Unexpected Redis alias source');
  }
  const canonicalEntries = aliases.map(name => ({
    name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: 'REDIS_CONNECTION_STRING', optional: false } },
  }));
  const alreadyConfigured = redisEntries.length === 3 && canonicalEntries.every(expected =>
    redisEntries.some(entry => isDeepStrictEqual(entry, expected)));
  const desiredEnvironment: Record<string, unknown>[] = [];
  let inserted = false;
  environment.forEach((entry, entryIndex) => {
    if (normalizedAliases.has(normalize(names[entryIndex]!))) {
      if (!inserted) desiredEnvironment.push(...copyJson(canonicalEntries));
      inserted = true;
    } else desiredEnvironment.push(copyJson(entry));
  });
  const environmentPath = `/spec/template/spec/containers/${index}/env`;
  const originalSpec = copyJson(deployment.spec);
  const desiredSpec = copyJson(originalSpec);
  const desiredPod = record.parse(record.parse(desiredSpec.template).spec);
  const desiredContainers = z.array(record).parse(desiredPod.containers);
  desiredContainers[index]!.env = desiredEnvironment;
  desiredPod.containers = desiredContainers;
  (desiredSpec.template as Record<string, unknown>).spec = desiredPod;
  const patch: RedisAliasPatch[] = alreadyConfigured ? [] : [
    { op: 'test', path: '/metadata/uid', value: plan.expectedDeploymentUid },
    { op: 'test', path: '/metadata/resourceVersion', value: plan.expectedResourceVersion },
    { op: 'test', path: '/spec', value: copyJson(originalSpec) },
    { op: 'replace', path: environmentPath, value: copyJson(desiredEnvironment) },
  ];
  return {
    summary: {
      status: 'PREPARED_NOT_EXECUTABLE' as const, correlationId: plan.correlationId,
      context: 'akskoreneet', namespace: 'default', deployment: deploymentName,
      canonicalSecret: 'korenet-secrets', canonicalKey: 'REDIS_CONNECTION_STRING', alreadyConfigured,
      productionMutated: false, sourceVerified: false, approvalVerified: false, preflightVerified: false,
    },
    patch,
    prepareRollback(currentClusterUid: string, currentSnapshot: unknown): RedisAliasPatch[] {
      const current = deploymentSchema.safeParse(currentSnapshot);
      if (currentClusterUid !== plan.expectedClusterUid || !current.success ||
          current.data.metadata.uid !== plan.expectedDeploymentUid || current.data.metadata.deletionTimestamp) {
        throw new Error('Rollback identity changed');
      }
      if (isDeepStrictEqual(current.data.spec, originalSpec)) return [];
      if (!isDeepStrictEqual(current.data.spec, desiredSpec)) throw new Error('Rollback refused: concurrent spec change');
      return [
        { op: 'test', path: '/metadata/uid', value: plan.expectedDeploymentUid },
        { op: 'test', path: '/metadata/resourceVersion', value: current.data.metadata.resourceVersion },
        { op: 'test', path: '/spec', value: copyJson(desiredSpec) },
        { op: 'replace', path: environmentPath, value: copyJson(originalEnvironment) },
      ];
    },
  };
}
