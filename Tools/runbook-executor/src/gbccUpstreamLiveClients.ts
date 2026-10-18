import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { z } from 'zod';
import { apiRedisKube } from './apiRedisAliasRunbook';
import { GBCC_DESIRED_URL, GbccRepairClients } from './gbccUpstreamRepairRunbook';

const namespace = 'korenet-copilot';
const deploymentName = 'mcp-gbcc';
const backendService = 'korenet-akskoreneet-gbcc-transactionflow';
const mcpOrigin = 'https://mcp-gbcc.korenet.cloud';
const dashboardPath = '/api/v1/gbcc/dashboard';
const objectSchema = z.record(z.unknown());
export interface GbccLiveBindings {
  authorize: GbccRepairClients['authorize'];
  verifyAuditSink: GbccRepairClients['verifyAuditSink'];
  audit: GbccRepairClients['audit'];
  authenticatedFetch: typeof fetch;
  kube?: typeof apiRedisKube;
}

async function boundedJson(response: Response): Promise<unknown> {
  if (response.status !== 200 || !response.body ||
      !/^application\/json(?:\s*;|$)/i.test(response.headers.get('content-type') ?? '')) {
    await response.body?.cancel();
    throw new Error('GBCC_AUTHENTICATED_READ_FAILED');
  }
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let length = 0;
  try {
    for (;;) {
      const item = await reader.read();
      if (item.done) break;
      length += item.value.length;
      if (length > 1024 * 1024) throw new Error('GBCC_RESPONSE_LIMIT');
      chunks.push(item.value);
    }
    return JSON.parse(Buffer.concat(chunks).toString('utf8')) as unknown;
  } finally {
    await reader.cancel();
  }
}

function dashboardSucceeded(body: unknown): void {
  const report = objectSchema.parse(body);
  if (Object.keys(report).length === 0 || report.success === false || report.ok === false ||
      ['ERROR', 'FAILED'].includes(String(report.status).toUpperCase()) || report.error !== undefined) {
    throw new Error('GBCC_DASHBOARD_REJECTED');
  }
}

export function createGbccLiveClients(correlationId: string, bindings: GbccLiveBindings): GbccRepairClients {
  z.string().uuid().parse(correlationId);
  for (const required of ['authorize', 'verifyAuditSink', 'audit', 'authenticatedFetch'] as const) {
    if (typeof bindings[required] !== 'function') throw new Error('GBCC_LIVE_BINDING_REQUIRED');
  }
  const kube = bindings.kube ?? apiRedisKube;
  const read = async (resource: 'deployment' | 'service' | 'endpoints', name: string, targetNamespace: string) =>
    objectSchema.parse(JSON.parse(await kube(['-n', targetNamespace, 'get', resource, name, '-o', 'json'], undefined, 25000)));
  const authenticatedFetch: typeof fetch = async (input, init) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    const backend = url.origin === new URL(GBCC_DESIRED_URL).origin && url.pathname === dashboardPath;
    const mcp = url.origin === mcpOrigin && url.pathname === '/mcp';
    if ((!backend && !mcp) || url.search || url.hash || url.username || url.password ||
        (backend && (init?.method ?? 'GET') !== 'GET') || (mcp && !['GET', 'POST', 'DELETE'].includes(init?.method ?? 'GET'))) {
      throw new Error('GBCC_FIXED_HTTP_TARGET_REQUIRED');
    }
    const headers = new Headers(init?.headers);
    if (headers.has('cookie')) throw new Error('GBCC_COOKIES_FORBIDDEN');
    headers.set('x-correlation-id', correlationId);
    headers.set('x-causation-id', correlationId);
    return bindings.authenticatedFetch(url, { ...init, headers, redirect: 'error', signal: AbortSignal.any([
      ...(init?.signal ? [init.signal] : []), AbortSignal.timeout(20000),
    ]) });
  };
  return {
    authorize: async (parameters, requestedCorrelationId) => {
      if (requestedCorrelationId !== correlationId) throw new Error('GBCC_CORRELATION_MISMATCH');
      await bindings.authorize(parameters, correlationId);
    },
    verifyAuditSink: bindings.verifyAuditSink,
    audit: async event => {
      if (event.correlationId !== correlationId) throw new Error('GBCC_AUDIT_CORRELATION_MISMATCH');
      await bindings.audit(event);
    },
    readDeployment: () => read('deployment', deploymentName, namespace),
    patchDeployment: async operations => {
      if (operations.length !== 5 || operations.slice(0, 4).some(operation => operation.op !== 'test') ||
          operations.slice(0, 4).map(operation => operation.path).join(',') !== '/metadata/uid,/metadata/resourceVersion,/metadata/generation,/spec') {
        throw new Error('GBCC_COMPARE_AND_SWAP_REQUIRED');
      }
      const before = z.object({ template: z.object({ spec: z.object({ containers: z.array(z.object({
        name: z.string(), env: z.array(z.object({ name: z.string(), value: z.string().optional() })).optional(),
      }).passthrough()) }).passthrough() }).passthrough() }).passthrough().parse(operations[3].value);
      const containerIndex = before.template.spec.containers.findIndex(container => container.name === deploymentName);
      const container = before.template.spec.containers[containerIndex];
      const envIndex = container?.env?.findIndex(entry => entry.name === 'GBCC_API_URL') ?? -1;
      const replacement = operations[4];
      if (containerIndex < 0 || envIndex < 0 || replacement.op !== 'replace' ||
          replacement.path !== `/spec/template/spec/containers/${containerIndex}/env/${envIndex}/value` ||
          ![GBCC_DESIRED_URL, 'http://gbcc-transactionflow.default.svc.cluster.local:8080'].includes(String(replacement.value))) {
        throw new Error('GBCC_URL_ONLY_PATCH_REQUIRED');
      }
      await kube(['-n', namespace, 'patch', 'deployment', deploymentName, '--type=json', '--patch-file=/dev/stdin', '-o', 'json'],
        JSON.stringify(operations), 25000);
    },
    waitForRollout: async () => {
      await kube(['-n', namespace, 'rollout', 'status', `deployment/${deploymentName}`, '--timeout=300s'], undefined, 330000);
    },
    verifyBackend: async () => {
      const service = await read('service', backendService, 'korenet');
      const endpoints = await read('endpoints', backendService, 'korenet');
      const metadata = z.object({ name: z.literal(backendService), namespace: z.literal('korenet'), deletionTimestamp: z.string().nullish() });
      if (metadata.parse(service.metadata).deletionTimestamp || metadata.parse(endpoints.metadata).deletionTimestamp) {
        throw new Error('GBCC_BACKEND_DELETING');
      }
      const spec = z.object({ selector: z.record(z.string()), ports: z.array(z.object({
        name: z.string(), port: z.number(), protocol: z.string().optional(),
      })), type: z.literal('ClusterIP') }).parse(service.spec);
      const subsets = z.array(z.object({ addresses: z.array(z.object({ ip: z.string().ip() })).optional(),
        ports: z.array(z.object({ name: z.string(), port: z.number(), protocol: z.string().optional() })),
      })).parse(endpoints.subsets);
      if (Object.keys(spec.selector).length === 0 || spec.ports.filter(port => port.name === 'http' && port.port === 80 &&
          (port.protocol ?? 'TCP') === 'TCP').length !== 1 ||
          !subsets.some(subset => subset.addresses?.length && subset.ports.some(port => port.name === 'http' && port.port === 8080 &&
            (port.protocol ?? 'TCP') === 'TCP'))) throw new Error('GBCC_BACKEND_NOT_READY');
      dashboardSucceeded(await boundedJson(await authenticatedFetch(`${GBCC_DESIRED_URL}${dashboardPath}`, { method: 'GET' })));
    },
    verifyMcpDashboard: async () => {
      const client = new Client({ name: 'gbcc-repair-verifier', version: '1.0.0' });
      try {
        await client.connect(new StreamableHTTPClientTransport(new URL(`${mcpOrigin}/mcp`), { fetch: authenticatedFetch }), { timeout: 20000 });
        const result = await client.callTool({ name: 'gbcc_getDashboard', arguments: { correlationId } }, undefined, { timeout: 20000 });
        const envelope = z.object({ isError: z.boolean().optional(), content: z.array(z.object({
          type: z.string(), text: z.string().optional(),
        }).passthrough()) }).parse(result);
        if (envelope.isError) throw new Error('GBCC_MCP_TOOL_FAILED');
        const text = envelope.content.find(item => item.type === 'text');
        if (!text || typeof text.text !== 'string' || Buffer.byteLength(text.text) > 1024 * 1024) throw new Error('GBCC_MCP_RESULT_REJECTED');
        const report = z.object({ correlationId: z.literal(correlationId), status: z.literal(200), data: z.unknown() }).parse(JSON.parse(text.text));
        dashboardSucceeded(report.data);
      } finally {
        await client.close();
      }
    },
  };
}