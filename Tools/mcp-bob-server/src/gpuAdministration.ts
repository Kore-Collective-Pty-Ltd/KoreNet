import { z } from 'zod';
import { runReadOnlyKubectl } from './operationsRuntime';

const resources = z.record(z.string()).optional();
const node = z.object({
  metadata: z.object({ name: z.string(), uid: z.string().uuid(), resourceVersion: z.string().min(1),
    labels: z.record(z.string()).default({}) }),
  spec: z.object({ unschedulable: z.boolean().default(false) }),
  status: z.object({ capacity: resources, allocatable: resources,
    conditions: z.array(z.object({ type: z.string(), status: z.string() })).default([]) }),
});
const controller = z.object({
  metadata: z.object({ name: z.string(), namespace: z.string(), generation: z.number() }),
  status: z.object({ desiredNumberScheduled: z.number(), numberReady: z.number(),
    updatedNumberScheduled: z.number().optional(), observedGeneration: z.number().optional() }).optional(),
});
const device = /^nvidia\.com\/(gpu|mig-[a-z0-9.-]+)(\.shared)?$/;
function units(map: Record<string, string> | undefined) {
  return Object.fromEntries(Object.entries(map ?? {}).filter(([key]) => device.test(key))
    .map(([key, value]) => [key, z.string().regex(/^\d+$/).parse(value)]));
}

export async function gpuInventory(run = runReadOnlyKubectl) {
  const list = await run(['get', 'nodes', '-o', 'json']);
  const nodes = z.object({ items: z.array(node) }).parse(JSON.parse(list)).items.flatMap(n => {
    const { name, uid, resourceVersion, labels } = n.metadata;
    const capacity = units(n.status.capacity);
    const allocatable = units(n.status.allocatable);
    if (!Object.keys(capacity).length && !Object.keys(allocatable).length &&
      labels['nvidia.com/gpu.present'] !== 'true' && !labels['nvidia.com/gpu.product']) return [];
    return [{ name, uid, resourceVersion, cordoned: n.spec.unschedulable,
      ready: n.status.conditions.find(c => c.type === 'Ready')?.status ?? 'Unknown',
      product: labels['nvidia.com/gpu.product'] ?? null, driver: labels['nvidia.com/cuda.driver-version.full'] ?? null,
      migStrategy: labels['nvidia.com/mig.strategy'] ?? null,
      sharing: labels['nvidia.com/gpu.sharing-strategy'] ?? null, capacity, allocatable }];
  });
  return { nodes, units: 'Kubernetes resource units. Free devices, physical GPU count and utilisation are unverified.' };
}

export async function gpuOperator(run = runReadOnlyKubectl) {
  const list = await run(['get', 'daemonsets.apps', '--all-namespaces', '-o', 'json']);
  const controllers = z.object({ items: z.array(controller) }).parse(JSON.parse(list)).items
    .filter(d => /nvidia|dcgm|gpu-feature-discovery/i.test(d.metadata.name))
    .map(({ metadata: m, status: s }) => ({ namespace: m.namespace, name: m.name,
      desired: s?.desiredNumberScheduled ?? null, ready: s?.numberReady ?? null,
      converged: !!s && s.observedGeneration === m.generation && s.desiredNumberScheduled > 0 &&
        s.numberReady === s.desiredNumberScheduled && s.updatedNumberScheduled === s.desiredNumberScheduled }));
  return { controllers, pluginDetected: controllers.some(d => /device-plugin/i.test(d.name)) };
}

// Produce a reviewable optimistic-concurrency patch. Bob has no node write permission.
export async function maintenance(name: string, uid: string, cordon: boolean, run = runReadOnlyKubectl) {
  const target = (await gpuInventory(run)).nodes.find(n => n.name === name && n.uid === uid);
  if (!target || target.cordoned === cordon) throw new Error('Missing, replaced or unchanged GPU node');
  if (!cordon && target.ready !== 'True') throw new Error('GPU node is not Ready');
  return { status: 'REVIEW_REQUIRED', target, patch: [
    { op: 'test', path: '/metadata/uid', value: uid },
    { op: 'test', path: '/metadata/resourceVersion', value: target.resourceVersion },
    { op: 'add', path: '/spec/unschedulable', value: cordon },
  ], affectsAllNodeWorkloads: true, evictsPods: false, executorBound: false };
}
