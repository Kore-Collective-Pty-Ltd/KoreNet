import { EventEmitter } from 'node:events';
import { request } from 'node:http';
import { afterEach, expect, jest, test } from '@jest/globals';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID, diagnoseApiConnectivity, dispatchApiConnectivityDiagnostic } from './apiConnectivityDiagnostic';

jest.mock('node:http', () => ({ request: jest.fn() }));
const correlationId = '6f1bd060-41d3-42d6-9d23-b5a9df6efe49';

function fixture() {
  const probe = Object.assign(new EventEmitter(), { end: jest.fn(), destroy: jest.fn() });
  jest.mocked(request).mockReturnValue(probe as unknown as ReturnType<typeof request>);
  const socket = new EventEmitter();
  const pending = diagnoseApiConnectivity(correlationId);
  probe.emit('socket', socket);
  return { probe, socket, pending };
}

afterEach(() => { jest.resetAllMocks(); jest.useRealTimers(); });

test.each([200, 204, 302, 401, 503])('reports HTTP %s without reading bodies or following redirects', async (statusCode) => {
  const { probe, socket, pending } = fixture();
  socket.emit('lookup', null, '10.0.0.1', 4, 'private-host');
  socket.emit('connect');
  const response = { statusCode, destroy: jest.fn(), headers: { location: 'https://private.invalid/secret' } };
  probe.emit('response', response);
  const result = await pending;
  expect(result).toMatchObject({ dns: 'RESOLVED', tcpConnected: true, httpStatus: statusCode,
    status: statusCode < 300 ? 'PASS' : 'FAIL', redirectsFollowed: false, responseBodyRead: false });
  expect(request).toHaveBeenCalledTimes(1);
  expect(request).toHaveBeenCalledWith({ hostname: 'korenet-api.default.svc.cluster.local', port: 8080,
    path: '/health', method: 'GET', agent: false, maxHeaderSize: 8192,
    headers: { 'X-Correlation-ID': correlationId, Accept: 'application/json' } });
  expect(response.destroy).toHaveBeenCalled();
  expect(probe.destroy).toHaveBeenCalled();
  expect(JSON.stringify(result)).not.toMatch(/private-host|10\.0\.0\.1|private.invalid/);
});

test.each(['ENOTFOUND', 'ECONNREFUSED', 'credential-value'])('reports only allowlisted network code %s', async (code) => {
  const { probe, socket, pending } = fixture();
  socket.emit('lookup', code === 'ENOTFOUND' ? new Error('secret') : null);
  probe.emit('error', Object.assign(new Error('sensitive upstream detail'), { code }));
  const result = await pending;
  expect(result).toMatchObject({ status: 'FAIL', tcpConnected: false, httpStatus: null,
    errorCode: code === 'credential-value' ? 'REQUEST_FAILED' : code });
  expect(result.dns).toBe(code === 'ENOTFOUND' ? 'FAILED' : 'RESOLVED');
  expect(JSON.stringify(result)).not.toMatch(/secret|sensitive|credential-value/);
});

test('destroys the request at the fixed deadline and ignores late events', async () => {
  jest.useFakeTimers();
  const { probe, socket, pending } = fixture();
  jest.advanceTimersByTime(5000);
  const result = await pending;
  expect(result).toMatchObject({ status: 'FAIL', dns: 'NOT_OBSERVED', errorCode: 'DEADLINE_EXCEEDED' });
  expect(probe.destroy).toHaveBeenCalled();
  socket.emit('lookup', null);
  socket.emit('connect');
  probe.emit('error', new Error('late sensitive failure'));
  expect(result.dns).toBe('NOT_OBSERVED');
  expect(result.tcpConnected).toBe(false);
  expect(jest.getTimerCount()).toBe(0);
});

test('rejects invalid correlation before network access', () => {
  expect(() => diagnoseApiConnectivity('not-a-uuid')).toThrow();
  expect(request).not.toHaveBeenCalled();
});

const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const validParameters = { tenantId, executionIntentObject: {
  runbookId: API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID,
  requestedAction: 'DIAGNOSE_INTERNAL_API_CONNECTIVITY', verificationOnly: true,
} };

test.each([
  { ...validParameters, target: 'http://untrusted.invalid' },
  { ...validParameters, tenantId: correlationId },
  { ...validParameters, executionIntentObject: { ...validParameters.executionIntentObject, verificationOnly: false } },
  { ...validParameters, executionIntentObject: { ...validParameters.executionIntentObject, extra: 'forbidden' } },
])('rejects invalid diagnostic scope before network access', async (parameters) => {
  expect(await dispatchApiConnectivityDiagnostic(correlationId, parameters, tenantId)).toMatchObject({
    status: 'FAILED', exitCode: 2, stderrTail: 'DIAGNOSTIC_SCOPE_REJECTED',
  });
  expect(request).not.toHaveBeenCalled();
});

test('fails closed without a configured executor tenant', async () => {
  expect(await dispatchApiConnectivityDiagnostic(correlationId, validParameters, undefined)).toMatchObject({ status: 'FAILED', exitCode: 2 });
  expect(request).not.toHaveBeenCalled();
});

test.each([200, 503])('dispatches fixed diagnostic with tenant-bound result for HTTP %s', async (statusCode) => {
  const probe = Object.assign(new EventEmitter(), { end: jest.fn(), destroy: jest.fn() });
  jest.mocked(request).mockReturnValue(probe as unknown as ReturnType<typeof request>);
  const pending = dispatchApiConnectivityDiagnostic(correlationId, validParameters, tenantId);
  probe.emit('response', { statusCode, destroy: jest.fn() });
  const result = await pending;
  expect(result.status).toBe(statusCode === 200 ? 'COMPLETED' : 'FAILED');
  expect(result.exitCode).toBe(statusCode === 200 ? 0 : 1);
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ tenantId, correlationId, httpStatus: statusCode });
});

test('registers through the existing gated executor and mandatory audit publisher', () => {
  const source = readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const registration = source.split('runbookId: API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID,')[1].split('runbookId: DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,')[0];
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  expect(registration).toContain("requiredParams: ['tenantId', 'executionIntentObject']");
  const handler = source.split('} else if (runbookId === API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID) {')[1].split('} else if (runbookId === DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID) {')[0];
  expect(handler).toContain("process.env['EXECUTOR_TENANT_ID']");
  expect(handler).toContain("await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors'");
  expect(handler).toContain('API_CONNECTIVITY_DIAGNOSTIC_FAILED');
});
