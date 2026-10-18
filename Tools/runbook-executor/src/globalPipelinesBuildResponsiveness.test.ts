import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { runAsyncProcess } from './asyncProcess';

test('GlobalPipelines build uses the nonblocking dispatcher and retains failure routing', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const start = source.indexOf('} else if (runbookId === GLOBALPIPELINES_IMAGE_BUILD_RUNBOOK_ID)');
  expect(start).toBeGreaterThan(0);
  const branch = source.slice(start, source.indexOf('} else if', start + 1));
  expect(branch).toContain('const dispatched = await dispatchSimplePythonRunbookAsync(');
  expect(branch).toContain("path.join('Scripts', 'rb_globalpipelines_image_build_001.py'), corrId,");
  expect(branch).toContain('confirmationPhrase, runbookId, parameters');
  expect(branch).toContain("dispatched.status !== 'COMPLETED'");
  expect(branch).toContain("'korenet-infrastructure-errors'");
  expect(branch).toContain('throw new Error(');
  expect(branch).not.toContain('spawnSync');
});

test('HTTP requests complete before a long-running build child finishes', async () => {
  const server = http.createServer((_request, response) => {
    response.writeHead(200, { 'Content-Type': 'application/json' });
    response.end('{"status":"responsive"}');
  });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  let settled = false;
  const child = runAsyncProcess(process.execPath,
    ['-e', "setTimeout(() => process.stdout.write('finished'), 1500)"],
    { cwd: process.cwd(), env: process.env, timeoutMs: 5000 })
    .finally(() => { settled = true; });
  try {
    const address = server.address() as AddressInfo;
    const result = await new Promise<{ status: number | undefined; body: string }>((resolve, reject) => {
      const request = http.get(`http://127.0.0.1:${address.port}/readyz`, response => {
        let body = '';
        response.setEncoding('utf8');
        response.on('data', (chunk: string) => { body += chunk; });
        response.on('end', () => resolve({ status: response.statusCode, body }));
        response.on('error', reject);
      });
      request.setTimeout(1000, () => request.destroy(new Error('HTTP blocked behind build')));
      request.on('error', reject);
    });
    expect(result).toEqual({ status: 200, body: '{"status":"responsive"}' });
    expect(settled).toBe(false);
    expect(await child).toMatchObject({ status: 'COMPLETED', exitCode: 0, stdoutTail: 'finished' });
  } finally {
    await child;
    await new Promise<void>((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
  }
}, 10000);
