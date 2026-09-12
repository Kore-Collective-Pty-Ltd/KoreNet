import { checkBackendReadiness } from './readiness';
import { spawn, ChildProcess } from 'node:child_process';
import { createServer } from 'node:net';
import { createServer as createHttpServer, Server } from 'node:http';
import { resolve } from 'node:path';
import config from './tools.json';
import branding from './branding.json';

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
  let backend: Server;
  let backendHealthy = false;
  let rejectedStatus: number | undefined;
  let processOutput = '';
  const requests: Array<{ method?: string; url?: string; authorization?: string; correlationId?: string | string[] }> = [];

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
    backend = createHttpServer((request, response) => {
      requests.push({ method: request.method, url: request.url, authorization: request.headers.authorization,
        correlationId: request.headers['x-correlation-id'] });
      if (rejectedStatus !== undefined && request.url !== '/redirect-target') {
        response.writeHead(rejectedStatus, { 'content-type': 'text/plain', location: '/redirect-target' });
        response.end('SYNTHETIC-UPSTREAM-PRIVATE-DIAGNOSTIC');
        return;
      }
      response.writeHead(backendHealthy ? 200 : 503, { 'content-type': 'application/json' });
      response.end(JSON.stringify({ fixture: 'synthetic-readonly-backend', records: [] }));
    });
    await new Promise<void>(resolveListening => backend.listen(0, '127.0.0.1', resolveListening));
    const backendAddress = backend.address();
    if (!backendAddress || typeof backendAddress === 'string') throw new Error('No backend test port');
    child = spawn(process.execPath, [resolve(__dirname, '../dist/index.js')], {
      env: {
        ...process.env,
        NODE_OPTIONS: '',
        VSCODE_INSPECTOR_OPTIONS: '',
        MCP_HTTP_ENABLED: 'true',
        HEALTH_PORT: String(port),
        KOREOPS_API_URL: `http://127.0.0.1:${backendAddress.port}`,
        HTTP_TIMEOUT_MS: '500',
        SERVICE_BUS_NAMESPACE_FQDN: '',
        API_TOKEN: 'synthetic-offline-test-token', JWT_BEARER: '', KORENET_PROD_TOKEN: '',
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    child.stdout?.on('data', (chunk: Buffer) => { processOutput += chunk.toString(); });
    child.stderr?.on('data', (chunk: Buffer) => { processOutput += chunk.toString(); });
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
    if (backend) await new Promise<void>((resolveClosed, reject) => backend.close(error => error ? reject(error) : resolveClosed()));
  });

  it('keeps liveness up but returns correlated 503 readiness', async () => {
    const correlationId = '81f728ea-19f9-4d27-bde8-439ebf771db1';
    expect((await fetch(`${base}/healthz`)).status).toBe(200);
    expect((await fetch(`${base}/health/live`)).status).toBe(200);
    const sharedResponse = await fetch(`${base}/health/ready`, { headers: { 'x-correlation-id': correlationId } });
    expect(sharedResponse.status).toBe(503);
    expect(await sharedResponse.json()).toMatchObject({ status: 'not-ready', correlationId });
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

  it('routes the entire read-only catalog with credentials and correlation without returning the bearer', async () => {
    const { Client } = await import('@modelcontextprotocol/sdk/client/index.js');
    const { StreamableHTTPClientTransport } = await import('@modelcontextprotocol/sdk/client/streamableHttp.js');
    const client = new Client({ name: 'koreops-integration', version: '1.0.0' });
    const correlationId = '81f728ea-19f9-4d27-bde8-439ebf771db1';
    backendHealthy = true;
    try {
      await client.connect(new StreamableHTTPClientTransport(new URL(`${base}/mcp`)));
      expect(client.getServerVersion()).toMatchObject({ name: 'mcp-koreops-server', title: 'KoreNation KoreOps' });
      expect(client.getServerVersion()?.icons).toEqual(branding.icons.map(({ src, mimeType, sizes }) => ({ src, mimeType, sizes })));
      expect((await client.listTools()).tools.map(tool => tool.name).sort()).toEqual(config.tools.map(tool => tool.name).sort());
      requests.length = 0;
      for (const tool of config.tools) {
        const args: Record<string, string> = { correlationId };
        for (const parameter of tool.params) args[parameter.name] = parameter.name === 'koreId' ? 'SYNTHETIC/REFERENCE' : correlationId;
        const result = await client.callTool({ name: tool.name, arguments: args });
        expect(result.isError).not.toBe(true);
        expect(JSON.stringify(result)).toContain('synthetic-readonly-backend');
        expect(JSON.stringify(result)).not.toContain('synthetic-offline-test-token');
      }
      expect(requests).toHaveLength(config.tools.length);
      for (const request of requests) expect(request).toMatchObject({ method: 'GET', correlationId, authorization: 'Bearer synthetic-offline-test-token' });
      expect(requests.map(request => request.url)).toContain('/api/v1/koreops/uetr/search-by-kore-id?koreId=SYNTHETIC%2FREFERENCE');
      expect((await fetch(`${base}/health/ready`)).status).toBe(200);
    } finally {
      backendHealthy = false;
      await client.close();
    }
  });

  it.each(config.tools.flatMap(tool =>
    [301, 302, 303, 307, 308, 400, 401, 403, 404, 408, 409, 413, 415, 422, 429, 500, 502, 503, 504, 507]
      .map(status => ({ tool, status, name: tool.name }))))(
    '$name rejects HTTP $status without following redirects or disclosing upstream diagnostics', async ({ tool, status }) => {
      const { Client } = await import('@modelcontextprotocol/sdk/client/index.js');
      const { StreamableHTTPClientTransport } = await import('@modelcontextprotocol/sdk/client/streamableHttp.js');
      const client = new Client({ name: 'koreops-adversarial', version: '1.0.0' });
      const correlationId = '81f728ea-19f9-4d27-bde8-439ebf771db1';
      rejectedStatus = status;
      requests.length = 0;
      processOutput = '';
      try {
        await client.connect(new StreamableHTTPClientTransport(new URL(`${base}/mcp`)));
        const args: Record<string, string> = { correlationId };
        const query = new URLSearchParams();
        let expectedPath = tool.path;
        for (const parameter of tool.params) {
          args[parameter.name] = 'SYNTHETIC-PRIVATE-LOOKUP';
          if (parameter.in === 'path') expectedPath = expectedPath.replace(`{${parameter.name}}`, encodeURIComponent(args[parameter.name]));
          else query.append(parameter.name, args[parameter.name]);
        }
        if (query.size) expectedPath += `?${query.toString()}`;
        const result = await client.callTool({ name: tool.name, arguments: args });
        expect(result.isError).toBe(true);
        expect(JSON.stringify(result)).toContain(`HTTP ${status}`);
        expect(JSON.stringify(result)).toContain(correlationId);
        expect(requests).toHaveLength(1);
        expect(requests[0]).toMatchObject({ method: 'GET', url: expectedPath, correlationId,
          authorization: 'Bearer synthetic-offline-test-token' });
        expect(requests[0].url).not.toBe('/redirect-target');
        for (const privateValue of ['SYNTHETIC-UPSTREAM-PRIVATE-DIAGNOSTIC', 'SYNTHETIC-PRIVATE-LOOKUP', 'synthetic-offline-test-token']) {
          expect(JSON.stringify(result)).not.toContain(privateValue);
          expect(processOutput).not.toContain(privateValue);
        }
      } finally {
        rejectedStatus = undefined;
        await client.close();
      }
    },
  );
});