import { EventEmitter } from 'node:events';
import { request } from 'node:http';
import { afterEach, expect, jest, test } from '@jest/globals';
import { diagnoseApiConnectivity } from './apiConnectivityDiagnostic';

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