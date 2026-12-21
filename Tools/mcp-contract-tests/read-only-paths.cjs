const assert = require('node:assert/strict');
const { createServer } = require('node:http');
const { spawn } = require('node:child_process');
const { createRequire } = require('node:module');
const { resolve } = require('node:path');
const { once } = require('node:events');
const { readFileSync } = require('node:fs');
const { createHash } = require('node:crypto');

async function main() {
  const root = process.cwd();
  const localRequire = createRequire(resolve(root, 'package.json'));
  const config = localRequire('./src/tools.json');
  const { Client } = localRequire('@modelcontextprotocol/sdk/client/index.js');
  const { StreamableHTTPClientTransport } = localRequire('@modelcontextprotocol/sdk/client/streamableHttp.js');
  const correlationId = '81f728ea-19f9-4d27-bde8-439ebf771db1';
  const token = 'SYNTHETIC-TEST-BEARER';
  const privateBody = 'SYNTHETIC-PRIVATE-UPSTREAM-BODY';
  const statuses = [301, 302, 307, 308, 401, 403, 404, 429, 500, 503];
  const requests = [];
  let status = 200;
  let output = '';
  let child;
  let client;
  const backend = createServer((request, response) => {
    requests.push({ url: request.url, method: request.method, token: request.headers.authorization,
      correlationId: request.headers['x-correlation-id'] });
    response.writeHead(request.url === '/redirect-target' ? 200 : status,
      { 'content-type': 'application/json', location: '/redirect-target' });
    response.end(status === 200 ? JSON.stringify({ synthetic: true, records: [] }) : privateBody);
  });
  const reservation = createServer();
  try {
    backend.listen(0, '127.0.0.1');
    await once(backend, 'listening');
    reservation.listen(0, '127.0.0.1');
    await once(reservation, 'listening');
    const port = reservation.address().port;
    await new Promise(resolveClosed => reservation.close(resolveClosed));
    child = spawn(process.execPath, [resolve(root, 'dist/index.js')], {
      env: { ...process.env, NODE_OPTIONS: '', VSCODE_INSPECTOR_OPTIONS: '',
        MCP_HTTP_ENABLED: 'true', HEALTH_PORT: String(port), HTTP_TIMEOUT_MS: '1000',
        SERVICE_BUS_NAMESPACE_FQDN: '', API_TOKEN: token, JWT_BEARER: '', KORENET_PROD_TOKEN: '',
        [config.baseEnv]: `http://127.0.0.1:${backend.address().port}` },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    await new Promise((resolveStarted, reject) => {
      const timer = setTimeout(() => reject(new Error('Synthetic MCP startup timed out')), 15000);
      child.once('error', error => { clearTimeout(timer); reject(error); });
      child.once('exit', () => { clearTimeout(timer); reject(new Error('MCP exited before startup')); });
      child.stderr.on('data', chunk => { output += chunk; });
      child.stdout.on('data', chunk => {
        output += chunk;
        if (output.includes('Health server listening')) { clearTimeout(timer); resolveStarted(); }
      });
    });
    client = new Client({ name: 'synthetic-path-contract', version: '1.0.0' });
    await client.connect(new StreamableHTTPClientTransport(new URL(`http://127.0.0.1:${port}/mcp`)));
    assert.match(client.getServerVersion().title, /^KoreNation /);
    const branding = localRequire('./src/branding.json');
    assert.equal(branding.profile, 'omega_full');
    assert.equal(branding.usage, 'Display branding only; not transaction attestation or certification');
    assert.deepEqual(branding.icons.map(icon => icon.name), ['crest', 'seal', 'logo', 'omega_full']);
    assert.deepEqual(client.getServerVersion().icons, branding.icons.map(({ src, mimeType, sizes }) => ({ src, mimeType, sizes })));
    for (const icon of branding.icons) {
      assert.equal(createHash('sha256').update(readFileSync(resolve(root, '../..', icon.source))).digest('hex'), icon.sourceSha256);
      const png = Buffer.from(icon.src.split(',')[1], 'base64');
      assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
      assert.equal(png.readUInt32BE(16), 128);
      assert.equal(png.readUInt32BE(20), 128);
    }
    const catalog = (await client.listTools()).tools;
    assert.deepEqual(catalog.map(tool => tool.name).sort(), config.tools.map(tool => tool.name).sort());
    assert(catalog.every(tool => tool.description.startsWith('KoreNation ')));
    let failureCases = 0;
    for (const tool of config.tools) {
      const args = { correlationId };
      let expectedPath = tool.path;
      const query = new URLSearchParams();
      for (const parameter of tool.params ?? []) {
        args[parameter.name] = 'SYNTHETIC-PRIVATE-REFERENCE';
        if (parameter.in === 'path') expectedPath = expectedPath.replace(`{${parameter.name}}`, args[parameter.name]);
        else query.append(parameter.name, args[parameter.name]);
      }
      if (query.size) expectedPath += `?${query}`;
      for (const responseStatus of [200, ...statuses]) {
        status = responseStatus;
        requests.length = 0;
        output = '';
        const result = await client.callTool({ name: tool.name, arguments: args });
        assert.equal(requests.length, 1);
        assert.deepEqual(requests[0], { url: expectedPath, method: 'GET', token: `Bearer ${token}`, correlationId });
        const serialized = JSON.stringify(result);
        assert(serialized.includes(correlationId));
        assert(!serialized.includes(token));
        if (status === 200) { assert(!result.isError); assert(serialized.includes('synthetic')); }
        else {
          assert.equal(result.isError, true);
          assert(serialized.includes(`HTTP ${status}`));
          for (const value of [token, privateBody, 'SYNTHETIC-PRIVATE-REFERENCE']) {
            assert(!serialized.includes(value));
            assert(!output.includes(value));
          }
          failureCases += 1;
        }
      }
    }
    console.log(JSON.stringify({ service: config.service, paths: config.tools.length,
      failureCases, casesPerPath: statuses.length, successfulRoutes: config.tools.length, passed: true, syntheticOnly: true }));
  } finally {
    try { if (client) await client.close(); }
    finally {
      if (child && child.exitCode === null) {
        const exited = once(child, 'exit');
        child.kill();
        await exited;
      }
      backend.closeAllConnections();
      await new Promise(resolveClosed => backend.close(resolveClosed));
      if (reservation.listening) await new Promise(resolveClosed => reservation.close(resolveClosed));
    }
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });