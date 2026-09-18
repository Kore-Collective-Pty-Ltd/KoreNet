import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';

assert.notEqual(process.getuid(), 0, 'Container must not run as root');
for (const path of ['/usr/local/lib/node_modules', '/usr/local/bin', '/opt']) {
  for (const name of readdirSync(path)) {
    assert.doesNotMatch(name, /^(npm|npx|corepack|yarn|yarnpkg|pnpm|pnpx)(?:-|$)/,
      `Build-only package manager shipped: ${path}/${name}`);
  }
}
for (const path of ['/app/.env', '/app/data', '/app/tests', '/app/server/app.test.mjs', '/app/config/internal-deployment-handoff.json']) {
  assert.equal(existsSync(path), false, `Private or test input shipped: ${path}`);
}
const require = createRequire('/app/package.json');
const sharp = require('sharp');
const image = await sharp({ create: { width: 320, height: 240, channels: 3, background: '#16634f' } }).png().toBuffer();
assert.equal((await sharp(image).metadata()).width, 320);
assert.ok(readFileSync('/app/dist/index.html', 'utf8').includes('KoreKYC'));
const child = spawn(process.execPath, ['/app/server/index.mjs'], { stdio: ['ignore', 'pipe', 'pipe'] });
let stderr = '';
child.stderr.on('data', data => { stderr += data.toString(); });
const exited = new Promise(resolve => child.once('exit', (code, signal) => resolve({ code, signal })));
try {
  await new Promise((resolve, reject) => {
    let buffer = '';
    const timeout = setTimeout(() => reject(new Error('Container startup timed out')), 15000);
    const stopped = () => { clearTimeout(timeout); reject(new Error('Server exited before startup')); };
    child.once('exit', stopped);
    child.once('error', error => { clearTimeout(timeout); reject(error); });
    child.stdout.on('data', data => {
      buffer += data.toString();
      let newline;
      while ((newline = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, newline);
        buffer = buffer.slice(newline + 1);
        try {
          if (JSON.parse(line).eventType === 'server.started') {
            clearTimeout(timeout); child.removeListener('exit', stopped); resolve();
          }
        } catch { reject(new Error('Server emitted a non-JSON log')); clearTimeout(timeout); }
      }
    });
  });
  const request = (path, options = {}) => fetch(`http://127.0.0.1:5187${path}`, { ...options, signal: AbortSignal.timeout(5000) });
  assert.equal((await request('/')).status, 200);
  assert.equal((await request('/icon-192.png')).status, 200);
  assert.equal((await request('/health/live')).status, 200);
  assert.equal((await request('/health/ready')).status, 503);
  const config = await (await request('/api/config')).json();
  assert.equal(config.configured, false);
  assert.equal(config.mode, 'OMEGA_FULL');
  assert.equal(config.biometricVerification, 'not_configured');
  assert.equal((await request('/api/cases', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).status, 503);
  const runtimeHashes = Object.fromEntries(['package.json', ...['app.mjs', 'domain.mjs', 'index.mjs', 'store.mjs',
    'verification.mjs', 'verification-cases.mjs', 'operations.mjs'].map(name => `server/${name}`)]
    .map(path => [path, createHash('sha256').update(readFileSync(`/app/${path}`)).digest('hex')]));
  process.stdout.write(`${JSON.stringify({ status: 'PASS', uid: process.getuid(), imageDecoder: 'PASS', runtimeHashes,
    packageManagers: 'ABSENT', publicAssets: 'PASS', unconfiguredCollection: 'BLOCKED', readiness: 'NOT_READY', productionExecuted: false })}\n`);
} finally {
  child.kill('SIGTERM');
  const killTimer = setTimeout(() => child.kill('SIGKILL'), 5000);
  const result = await exited;
  clearTimeout(killTimer);
  assert.equal(result.code, 0, 'Server did not shut down gracefully');
  assert.ok(!stderr.includes('UnhandledPromiseRejection'), 'Unhandled server rejection');
}