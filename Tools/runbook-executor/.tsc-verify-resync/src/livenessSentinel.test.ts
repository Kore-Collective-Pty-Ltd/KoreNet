import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';

import * as ts from 'typescript';

import {
  BUSY_GRACE_MS,
  DEFAULT_LIVENESS_PORT,
  IDLE_GRACE_MS,
  livenessWorkerPath,
  startLivenessSentinel,
} from './livenessSentinel';

const PORT = 18099;

/**
 * The sentinel spawns a real worker FILE, so the compiled worker has to exist.
 * CI runs `npm test` before `npm run build`, so dist/ is usually absent here.
 * Compile just this one module on demand rather than making the suite depend
 * on build ordering — a test that only passes after a build is a test that
 * silently stops protecting anything the moment the ordering changes.
 */
function ensureWorkerBuilt(): void {
  const target = livenessWorkerPath();
  if (fs.existsSync(target)) {
    return;
  }
  // Compile with the project's own tsconfig, so the worker is built exactly the
  // way `npm run build` would build it. Hand-rolled options drift: omitting
  // esModuleInterop alone is enough to make the worker's default imports
  // resolve to undefined at runtime.
  const configPath = path.join(__dirname, '..', 'tsconfig.json');
  const { config } = ts.readConfigFile(configPath, ts.sys.readFile);
  const { options } = ts.parseJsonConfigFileContent(
    config,
    ts.sys,
    path.dirname(configPath),
  );
  const source = path.join(__dirname, 'livenessWorker.ts');
  const { outputText } = ts.transpileModule(fs.readFileSync(source, 'utf8'), {
    compilerOptions: { ...options, noEmit: false, module: ts.ModuleKind.CommonJS },
  });
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, outputText);
}

function get(path: string): Promise<{ status: number; body: Record<string, unknown> }> {
  return new Promise((resolve, reject) => {
    const req = http.get({ host: '127.0.0.1', port: PORT, path, timeout: 4000 }, res => {
      let raw = '';
      res.on('data', chunk => (raw += chunk));
      res.on('end', () =>
        resolve({ status: res.statusCode ?? 0, body: raw ? JSON.parse(raw) : {} }),
      );
    });
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error('liveness request timed out')));
  });
}

/** The whole point: prove it answers while the main event loop is blocked. */
function blockEventLoop(ms: number): void {
  const until = Date.now() + ms;
  while (Date.now() < until) {
    /* deliberately synchronous, exactly like spawnSync */
  }
}

describe('liveness sentinel', () => {
  let sentinel: ReturnType<typeof startLivenessSentinel>;

  beforeAll(async () => {
    ensureWorkerBuilt();
    sentinel = startLivenessSentinel(PORT);
    await new Promise(resolve => setTimeout(resolve, 300));
  });

  afterAll(async () => {
    await sentinel.stop();
  });

  test('answers while the main event loop is blocked by a runbook', async () => {
    sentinel.markBusy('RB-TEST-001', 60_000);
    await new Promise(resolve => setTimeout(resolve, 50));

    // Block far longer than the 60s-equivalent probe window would tolerate,
    // scaled down so the test stays fast.
    blockEventLoop(1200);

    const res = await get('/healthz');
    expect(res.status).toBe(200);
    expect(res.body['state']).toBe('busy');
    sentinel.markIdle();
  });

  test('reports unhealthy once a runbook overruns its declared budget', async () => {
    // Negative budget puts the deadline in the past even after the grace window.
    sentinel.markBusy('RB-TEST-OVERRUN', -(BUSY_GRACE_MS + 5_000));
    await new Promise(resolve => setTimeout(resolve, 50));

    const res = await get('/healthz');
    expect(res.status).toBe(503);
    expect(res.body['state']).toBe('busy-overrun');
    sentinel.markIdle();
  });

  test('is healthy when idle and heartbeating', async () => {
    sentinel.markIdle();
    await new Promise(resolve => setTimeout(resolve, 50));

    const res = await get('/healthz');
    expect(res.status).toBe(200);
    expect(res.body['state']).toBe('idle');
  });

  test('grace windows are bounded, so a wedged executor is still failed', () => {
    expect(BUSY_GRACE_MS).toBeLessThanOrEqual(120_000);
    expect(IDLE_GRACE_MS).toBeLessThanOrEqual(120_000);
  });

  test('the deployed liveness probe targets the sentinel, not the blocked loop', () => {
    const manifest = fs.readFileSync(
      path.resolve(__dirname, '..', '..', '..', 'deploy', 'k8s', 'mcp-runbook-executor', 'deployment.yaml'),
      'utf8',
    );

    expect(manifest).toMatch(
      new RegExp(`- name: liveness\\s+containerPort: ${DEFAULT_LIVENESS_PORT}`),
    );
    expect(manifest).toMatch(
      /livenessProbe:\s+httpGet:\s+path: \/healthz\s+port: liveness/,
    );
    // Readiness must stay on the main loop: a busy executor is genuinely not
    // ready for new work, even though it must not be killed.
    expect(manifest).toMatch(
      /readinessProbe:\s+httpGet:\s+path: \/readyz\s+port: health/,
    );
  });
});
