import { z } from 'zod';
import { runReadOnlyKubectl } from './operationsRuntime';

const metadata = z.object({ name: z.string(), namespace: z.string(), labels: z.record(z.string()).optional(), annotations: z.record(z.string()).optional() });
const ingressSchema = z.object({ metadata, spec: z.object({ ingressClassName: z.string().optional(), rules: z.array(z.object({
  host: z.string().optional(), http: z.object({ paths: z.array(z.object({ path: z.string().optional(), pathType: z.string(),
    backend: z.object({ service: z.object({ name: z.string(), port: z.object({ name: z.string().optional(), number: z.number().optional() }) }).optional() }) })) }).optional(),
})).optional() }) });
const serviceSchema = z.object({ metadata, spec: z.object({ type: z.string().optional(), externalName: z.string().optional(), ports: z.array(z.object({ port: z.number(), name: z.string().optional() })).default([]) }) });
const sliceSchema = z.object({ metadata, endpoints: z.array(z.object({ conditions: z.object({ ready: z.boolean().nullable().optional() }).optional(), addresses: z.array(z.string()) })).nullable().transform(items => items ?? []) });

export function classifyIngressInventory(ingressInput: unknown, serviceInput: unknown, sliceInput: unknown) {
  const ingresses = z.object({ items: z.array(ingressSchema) }).parse(ingressInput).items;
  const services = z.object({ items: z.array(serviceSchema) }).parse(serviceInput).items;
  const slices = z.object({ items: z.array(sliceSchema) }).parse(sliceInput).items;
  const routes = ingresses.flatMap(ingress => (ingress.spec.rules ?? []).flatMap(rule => (rule.http?.paths ?? []).map(route => {
    const backend = route.backend.service;
    const service = services.find(item => item.metadata.namespace === ingress.metadata.namespace && item.metadata.name === backend?.name);
    const endpoints = slices.filter(item => item.metadata.namespace === ingress.metadata.namespace && item.metadata.labels?.['kubernetes.io/service-name'] === backend?.name);
    const ready = endpoints.some(item => item.endpoints.some(endpoint => endpoint.addresses.length && endpoint.conditions?.ready === true));
    const status = !backend ? 'RESOURCE_BACKEND_REVIEW' : !service ? 'MISSING_SERVICE'
      : service.spec.type === 'ExternalName' ? 'EXTERNAL_BACKEND_UNVERIFIED'
      : !service.spec.ports.some(port => backend.port.number === port.port || (!!backend.port.name && backend.port.name === port.name)) ? 'SERVICE_PORT_MISMATCH'
        : !endpoints.length ? 'ENDPOINTS_UNKNOWN' : !ready ? 'NO_READY_ENDPOINTS' : 'BACKEND_PRESENT';
    return { namespace: ingress.metadata.namespace, ingress: ingress.metadata.name, host: rule.host ?? '*', path: route.path ?? '/', pathType: route.pathType,
      ingressClass: ingress.spec.ingressClassName ?? ingress.metadata.annotations?.['kubernetes.io/ingress.class'] ?? '',
      backend: backend ?? null, status, authenticationConfigured: !!ingress.metadata.annotations?.['nginx.ingress.kubernetes.io/auth-url'],
      canary: ingress.metadata.annotations?.['nginx.ingress.kubernetes.io/canary'] === 'true' };
  })));
  const groups = new Map<string, typeof routes>();
  routes.forEach(route => {
    const key = JSON.stringify([route.ingressClass, route.host, route.path, route.pathType]);
    groups.set(key, [...(groups.get(key) ?? []), route]);
  });
  const overlaps = [...groups.values()].filter(group => group.length > 1).map(group => ({
    host: group[0]!.host, path: group[0]!.path, ingressClass: group[0]!.ingressClass,
    classification: group.some(route => route.canary) ? 'CANARY_OVERLAP_REVIEW' : 'DUPLICATE_ROUTE',
    owners: group.map(route => ({ namespace: route.namespace, ingress: route.ingress, backend: route.backend })),
  }));
  return { observedAt: new Date().toISOString(), context: 'akskoreneet', readOnly: true,
    limitations: ['Configuration and EndpointSlice observations only; no authenticated application or bank-readiness claim', '401/403 are not treated as routing failures', 'Other ingress-controller classes and canary routing require controller-specific review'],
    routes, overlaps };
}

export async function auditIngress(run = runReadOnlyKubectl) {
  const read = async (kind: string) => JSON.parse(await run(['get', kind, '-A', '-o', 'json'])) as unknown;
  return classifyIngressInventory(await read('ingresses.networking.k8s.io'), await read('services'), await read('endpointslices.discovery.k8s.io'));
}