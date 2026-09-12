import { checkBackendReadiness } from './readiness';
import { spawn, ChildProcess } from 'node:child_process';
import { createServer } from 'node:net';
import { resolve } from 'node:path';

describe('backend readiness', () => {
  it('requires a successful backend readiness response', async () => {
    await expect(checkBackendReadiness(async () => ({ status: 200 }))).resolves.toBe(true);
  });

  it.each([204, 302, 401, 503])('rejects HTTP %s', async (status) => {
    await expect(checkBackendReadiness(async () => ({ status }))).resolves.toBe(false);
  });

  it('propagates unavailable backends for correlated error reporting', async () => {
    await expect(checkBackendReadiness(async () => { throw new Error('fetch failed'); })).rejects.toThrow('fetch failed');
  });
});

describe('MCP process failure responses', () => {
  let child: ChildProcess;
  let base: string;

  beforeAll(async () => {
    const port = await new Promise<number>((resolvePort) => {
      const server = createServer();
      server.listen(0, '127.0.0.1', () => {
        const address = server.address();
        if (!address || typeof address === 'string') throw new Error('No test port');
        server.close(() => resolvePort(address.port));
      });
    });
    base = `http://127.0.0.1:${port}`;
    child = spawn(process.execPath, [resolve(__dirname, '../dist/index.js')], {
      env: {
        ...process.env,
        NODE_OPTIONS: '',
        VSCODE_INSPECTOR_OPTIONS: '',
        MCP_HTTP_ENABLED: 'true',
        HEALTH_PORT: String(port),
        KOREOPS_API_URL: 'http://127.0.0.1:1',
        HTTP_TIMEOUT_MS: '500',
        SERVICE_BUS_NAMESPACE_FQDN: '',
        API_TOKEN: '', JWT_BEARER: '', KORENET_PROD_TOKEN: '',
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    await new Promise<void>((resolveStarted, reject) => {
      let diagnostics = '';
      child.stderr?.on('data', (chunk: Buffer) => { diagnostics += chunk.toString(); });
      const timer = setTimeout(() => reject(new Error(`MCP startup timed out: ${diagnostics}`)), 10000);
      child.once('error', reject);
      child.once('exit', () => { clearTimeout(timer); reject(new Error('MCP exited before startup')); });
      child.stdout?.on('data', (chunk: Buffer) => {
        if (chunk.toString().includes('Health server listening')) {
          clearTimeout(timer);
          resolveStarted();
        }
      });
    });
  }, 15000);

  afterAll(async () => {
    if (child && child.exitCode === null) {
      await new Promise<void>((resolveExit) => { child.once('exit', () => resolveExit()); child.kill(); });
    }
  });

  it('keeps liveness up but returns correlated 503 readiness', async () => {
    const correlationId = '81f728ea-19f9-4d27-bde8-439ebf771db1';
    expect((await fetch(`${base}/healthz`)).status).toBe(200);
    const response = await fetch(`${base}/readyz`, { headers: { 'x-correlation-id': correlationId } });
    expect(response.status).toBe(503);
    expect(await response.json()).toMatchObject({ status: 'not-ready', correlationId });
  });

  it('returns an MCP error result instead of losing the failure response', async () => {
    const { Client } = await import('@modelcontextprotocol/sdk/client/index.js');
    const { StreamableHTTPClientTransport } = await import('@modelcontextprotocol/sdk/client/streamableHttp.js');
    const client = new Client({ name: 'koreops-regression', version: '1.0.0' });
    try {
      await client.connect(new StreamableHTTPClientTransport(new URL(`${base}/mcp`)));
      const result = await client.callTool({ name: 'koreops_searchByKoreId', arguments: {
        koreId: 'KORE-TXN-01132628/BCB6-8FDD',
        correlationId: '81f728ea-19f9-4d27-bde8-439ebf771db1',
      } });
      expect(result.isError).toBe(true);
      expect(JSON.stringify(result)).toContain('81f728ea-19f9-4d27-bde8-439ebf771db1');
      expect(JSON.stringify(result)).not.toContain('Invalid path param');
    } finally {
      await client.close();
    }
  });
});