import { GBCC_DESIRED_URL, GbccPatchOperation } from './gbccUpstreamRepairRunbook';
import { createGbccLiveClients } from './gbccUpstreamLiveClients';

const correlationId = '11111111-1111-4111-8111-111111111111';
function fixture() {
  const metadata = { name: 'korenet-akskoreneet-gbcc-transactionflow', namespace: 'korenet' };
  const service = { metadata, spec: { type: 'ClusterIP', selector: { app: 'gbcc' }, ports: [{ name: 'http', port: 80 }] } };
  const endpoints = { metadata, subsets: [{ addresses: [{ ip: '10.1.2.3' }], ports: [{ name: 'http', port: 8080 }] }] };
  const kube = jest.fn(async (args: string[], _input?: string, _timeout?: number) => {
    if (args.includes('service')) return JSON.stringify(service);
    if (args.includes('endpoints')) return JSON.stringify(endpoints);
    return JSON.stringify({ metadata: { name: 'mcp-gbcc' } });
  });
  const http = jest.fn<typeof fetch extends (...args: infer Arguments) => unknown ? Promise<Response> : never, Parameters<typeof fetch>>(
    async () => new Response(JSON.stringify({ status: 'healthy' }), { headers: { 'content-type': 'application/json' } }),
  );
  const authorize = jest.fn(async () => undefined);
  const audit = jest.fn(async () => undefined);
  const clients = createGbccLiveClients(correlationId, { kube, authenticatedFetch: http, authorize, audit,
    verifyAuditSink: async () => undefined });
  return { clients, kube, http, service, endpoints, audit, authorize };
}

test('deployment and rollout use only the fixed namespace and name', async () => {
  const { clients, kube } = fixture();
  await clients.readDeployment();
  await clients.waitForRollout();
  expect(kube).toHaveBeenNthCalledWith(1, ['-n', 'korenet-copilot', 'get', 'deployment', 'mcp-gbcc', '-o', 'json'], undefined, 25000);
  expect(kube).toHaveBeenNthCalledWith(2, ['-n', 'korenet-copilot', 'rollout', 'status', 'deployment/mcp-gbcc', '--timeout=300s'], undefined, 330000);
});

test('backend verification requires service, ready endpoints and authenticated correlated HTTP', async () => {
  const { clients, http } = fixture();
  await clients.verifyBackend();
  const [url, options] = http.mock.calls[0];
  expect(String(url)).toBe(new URL(`${GBCC_DESIRED_URL}/api/v1/gbcc/dashboard`).href);
  expect(options?.redirect).toBe('error');
  expect(new Headers(options?.headers).get('x-correlation-id')).toBe(correlationId);
  expect(new Headers(options?.headers).get('x-causation-id')).toBe(correlationId);
});

test.each(['selector', 'port', 'endpoints', 'http-error', 'empty', 'business-error', 'oversize'])('%s fails backend verification', async reason => {
  const { clients, service, endpoints, http } = fixture();
  if (reason === 'selector') service.spec.selector = {} as typeof service.spec.selector;
  if (reason === 'port') service.spec.ports[0].port = 8080;
  if (reason === 'endpoints') endpoints.subsets[0].addresses = [];
  if (reason === 'http-error') http.mockResolvedValue(new Response('{}', { status: 401 }));
  if (reason === 'empty') http.mockResolvedValue(new Response('{}', { headers: { 'content-type': 'application/json' } }));
  if (reason === 'business-error') http.mockResolvedValue(new Response('{"success":false}', { headers: { 'content-type': 'application/json' } }));
  if (reason === 'oversize') http.mockResolvedValue(new Response(' '.repeat(1024 * 1024 + 1), { headers: { 'content-type': 'application/json' } }));
  await expect(clients.verifyBackend()).rejects.toThrow();
});

test('patch payload goes through stdin with CAS guards rather than shell interpolation', async () => {
  const { clients, kube } = fixture();
  const patch: GbccPatchOperation[] = [
    { op: 'test', path: '/metadata/uid', value: correlationId },
    { op: 'test', path: '/metadata/resourceVersion', value: '1' },
    { op: 'test', path: '/metadata/generation', value: 1 },
    { op: 'test', path: '/spec', value: { template: { spec: { containers: [
      { name: 'mcp-gbcc', env: [{ name: 'GBCC_API_URL', value: 'old' }] },
    ] } } } },
    { op: 'replace', path: '/spec/template/spec/containers/0/env/0/value', value: GBCC_DESIRED_URL },
  ];
  await clients.patchDeployment(patch);
  expect(kube).toHaveBeenCalledWith(['-n', 'korenet-copilot', 'patch', 'deployment', 'mcp-gbcc', '--type=json', '--patch-file=/dev/stdin', '-o', 'json'], JSON.stringify(patch), 25000);
  await expect(clients.patchDeployment([{ ...patch[4], path: '/spec/replicas' }])).rejects.toThrow();
  expect(kube).toHaveBeenCalledTimes(1);
});

test('audit refuses another correlation ID without forwarding', async () => {
  const { clients, audit } = fixture();
  await expect(clients.audit({ runbookId: 'test', correlationId: '22222222-2222-4222-8222-222222222222', status: 'FAILED' })).rejects.toThrow();
  expect(audit).not.toHaveBeenCalled();
});