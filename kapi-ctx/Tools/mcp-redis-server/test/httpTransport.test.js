const { spawn } = require('node:child_process');
const net = require('node:net');
const path = require('node:path');
const readline = require('node:readline');
const { assertAzureManagedRedisUrl } = require('../dist/redisEndpointPolicy.js');

jest.setTimeout(90000);

const children = [];
const urls = [];
const headers = {
  Accept: 'application/json, text/event-stream',
  'Content-Type': 'application/json',
  'X-Correlation-ID': '92267189-9c7b-4c5e-9307-af642177be1a',
};

async function startServer() {
  const listener = net.createServer();
  await new Promise((resolve, reject) => {
    listener.once('error', reject);
    listener.listen(0, '127.0.0.1', resolve);
  });
  const port = listener.address().port;
  await new Promise((resolve, reject) => listener.close(error => error ? reject(error) : resolve()));
  const child = spawn(process.execPath, [path.resolve(__dirname, '../dist/index.js')], {
    env: {
      ...process.env,
      HEALTH_PORT: String(port),
      MCP_HTTP_ENABLED: 'true',
      PNR_PREFLIGHT_URL: 'http://127.0.0.1:1',
      PNR_PREFLIGHT_DISABLED: 'false',
      REDIS_URL: '',
      KORENET_REDIS_URL: '',
      SERVICE_BUS_NAMESPACE_FQDN: '',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  children.push(child);
  let diagnostics = '';
  child.stderr.on('data', data => { diagnostics = (diagnostics + data).slice(-4000); });
  await new Promise((resolve, reject) => {
    const lines = readline.createInterface({ input: child.stdout });
    const timer = setTimeout(() => reject(new Error(`Redis MCP test server startup timed out: ${diagnostics}`)), 30000);
    child.once('error', reject);
    child.once('exit', code => {
      clearTimeout(timer);
      lines.close();
      reject(new Error(`Redis MCP test server exited: ${code}: ${diagnostics}`));
    });
    lines.on('line', line => {
      if (line.includes('Health server listening')) {
        clearTimeout(timer);
        lines.close();
        child.stdout.resume();
        resolve();
      }
    });
  });
  return `http://127.0.0.1:${port}/mcp`;
}

async function rpc(url, body, extraHeaders = {}) {
  const response = await fetch(url, {
    method: 'POST', headers: { ...headers, ...extraHeaders },
    body: JSON.stringify(body), signal: AbortSignal.timeout(5000),
  });
  const text = await response.text();
  const json = response.headers.get('content-type')?.includes('text/event-stream')
    ? JSON.parse(text.split('\n').find(line => line.startsWith('data: ')).slice(6))
    : text ? JSON.parse(text) : undefined;
  return { response, json };
}

beforeAll(async () => {
  urls.push(await startServer(), await startServer());
});

afterAll(async () => {
  await Promise.all(children.map(child => new Promise(resolve => {
    if (child.exitCode !== null || child.signalCode !== null) return resolve();
    child.once('exit', resolve);
    child.kill();
  })));
});

test('initialization and subsequent tool discovery work on independent replicas without affinity', async () => {
  const initialized = await rpc(urls[0], {
    jsonrpc: '2.0', id: 1, method: 'initialize',
    params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'redis-transport-test', version: '1.0.0' } },
  });
  expect(initialized.response.status).toBe(200);
  expect(initialized.json.result.serverInfo.name).toBe('mcp-redis-server');

  const discovery = await rpc(urls[1], { jsonrpc: '2.0', id: 2, method: 'tools/list', params: {} });
  expect(discovery.response.status).toBe(200);
  expect(discovery.json.result.tools.map(tool => tool.name)).toEqual(expect.arrayContaining([
    'redis_get', 'redis_exists', 'redis_ttl', 'redis_set', 'redis_publish',
  ]));
  expect(initialized.response.headers.get('mcp-session-id')).toBeNull();
});

test('reconnecting clients do not require a retained process-local session', async () => {
  for (const url of urls) {
    const discovery = await rpc(url, { jsonrpc: '2.0', id: 3, method: 'tools/list', params: {} }, {
      'Mcp-Session-Id': 'session-from-before-a-restart',
    });
    expect(discovery.response.status).toBe(200);
    expect(discovery.json.result.tools.length).toBeGreaterThan(0);
  }
});

test.each(['GET', 'DELETE'])('%s cannot open or delete a retained HTTP session', async method => {
  const response = await fetch(urls[0], { method, headers, signal: AbortSignal.timeout(5000) });
  expect(response.status).toBe(405);
  expect((await response.json()).error).toBeDefined();
});

test.each([
  'rediss://approved-cache.redis.cache.windows.net:6380',
  'rediss://approved-cache.redis.azure.net:10000/0',
])('permits an Azure-managed TLS Redis endpoint %s', value => {
  expect(() => assertAzureManagedRedisUrl(value)).not.toThrow();
});

test.each([
  'redis://approved-cache.redis.cache.windows.net:6379',
  'redis://localhost:6379',
  'rediss://127.0.0.1:6380',
  'rediss://redis.default.svc.cluster.local:6379',
  'rediss://redis-master:6379',
  'rediss://approved-cache.redis.cache.windows.net.example.com:6380',
  'rediss://nested.cache.redis.cache.windows.net:6380',
  'rediss://redis.azure.net:10000',
  'rediss://approved-cache.redis.azure.net:10000?tls=false',
  'rediss://approved-cache.redis.azure.net:10000/#fragment',
  'invalid-value',
])('rejects a self-hosted, non-TLS or ambiguous Redis endpoint %s', value => {
  expect(() => assertAzureManagedRedisUrl(value)).toThrow('Azure-managed TLS endpoint');
});

test('endpoint validation never discloses embedded credentials', () => {
  const value = 'rediss://test-user:synthetic-secret@localhost:6380';
  try {
    assertAzureManagedRedisUrl(value);
    throw new Error('Expected invalid backend rejection');
  } catch (error) {
    expect(error.message).toContain('Azure-managed TLS endpoint');
    expect(error.message).not.toContain('synthetic-secret');
    expect(error.message).not.toContain('test-user');
  }
});