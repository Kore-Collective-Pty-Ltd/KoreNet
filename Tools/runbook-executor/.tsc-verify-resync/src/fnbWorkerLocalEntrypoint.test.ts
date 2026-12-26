import { open } from 'node:fs/promises';
import { ServiceBusClient } from '@azure/service-bus';
import { postTeamsAlert } from './teamsAlert';
import { dispatchLocalFnbWorkerRollout, FNB_WORKER_ROLLOUT_ID as id } from './fnbWorkerRolloutRunbook';
import { readFnbWorkerApprovalPacket, runFnbWorkerLocalRunner, loadFnbWorkerPreflight } from './fnbWorkerLocalRunner';

jest.mock('node:fs/promises', () => ({ open: jest.fn() }));
jest.mock('@azure/identity', () => ({ DefaultAzureCredential: jest.fn() }));
jest.mock('@azure/service-bus', () => ({ ServiceBusClient: jest.fn() }));
jest.mock('./approvalEnvelope', () => ({ loadTrustedAuthoritiesFromEnv: jest.fn(() => []) }));
jest.mock('./approvalNonceStore', () => ({ loadApprovalNonceStoreFromEnv: jest.fn(() => ({})) }));
jest.mock('./approvalAcceptanceReceipt', () => ({ loadApprovalReceiptSignerFromEnv: jest.fn(() => ({})) }));
jest.mock('./teamsAlert', () => ({ postTeamsAlert: jest.fn() }));
jest.mock('./fnbWorkerRolloutRunbook', () => ({
  FNB_WORKER_ROLLOUT_ID: 'RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001', dispatchLocalFnbWorkerRollout: jest.fn(),
}));
const correlationId = '512a93fa-cd52-4e2b-8fb5-e7ee51331c14';
const env = { EXECUTOR_TENANT_ID: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
  SERVICE_BUS_NAMESPACE_FQDN: 'test.servicebus.windows.net', TEAMS_WEBHOOK_URL: 'https://example.test/synthetic',
  PNR_PREFLIGHT_URL: 'https://pnr.korenet.cloud', PNR_PREFLIGHT_TOKEN: 'synthetic-operations-key',
  PNR_INGRESS_BEARER: 'synthetic-fleet-bearer' };
const packet = () => ({ runbookId: id, parameters: { execute: false }, correlationId,
  confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${id}`,
  approvalEnvelope: { version: 1, algorithm: 'RS256', authorityId: 'test', authorityRole: 'operator',
    sourceChannel: 'test', runbookId: id, correlationId, parametersSha256: 'a'.repeat(64),
    nonce: 'abcdefghijklmnop', issuedAt: '2026-09-18T09:00:00Z', expiresAt: '2026-09-18T09:04:00Z',
    signature: 'synthetic-signature' },
});
const closeFile = jest.fn();
const closeBus = jest.fn();
const closeSender = jest.fn();
const sendMessages = jest.fn();
function mockPacket(bytes: Buffer, reportedSize = bytes.length) {
  let offset = 0;
  (open as jest.Mock).mockResolvedValue({ close: closeFile,
    stat: async () => ({ isFile: () => true, size: reportedSize }),
    read: async (buffer: Buffer, target: number, count: number) => {
      const length = Math.min(count, bytes.length - offset);
      bytes.copy(buffer, target, offset, offset + length); offset += length;
      return { bytesRead: length };
    },
  });
}
beforeEach(() => {
  jest.clearAllMocks();
  closeFile.mockResolvedValue(undefined); closeBus.mockResolvedValue(undefined); closeSender.mockResolvedValue(undefined);
  sendMessages.mockResolvedValue(undefined); (postTeamsAlert as jest.Mock).mockResolvedValue(undefined);
  (ServiceBusClient as unknown as jest.Mock).mockImplementation(() => ({ close: closeBus,
    createSender: () => ({ sendMessages, close: closeSender }) }));
  mockPacket(Buffer.from(JSON.stringify(packet())));
  (dispatchLocalFnbWorkerRollout as jest.Mock).mockImplementation(async (_parameters, correlation, _phrase, _envelope, deps) => {
    await deps.report({ correlationId: correlation, runbookId: id, eventType: 'test.result', severity: 'HIGH', outcome: 'VERIFIED' });
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: '{}', stderrTail: '' };
  });
  jest.spyOn(process.stdout, 'write').mockReturnValue(true);
  jest.spyOn(process.stderr, 'write').mockReturnValue(true);
});
afterEach(() => jest.restoreAllMocks());
test('fixed packet is validated, dispatched and audited with resources closed', async () => {
  expect(await runFnbWorkerLocalRunner(env)).toBe(0);
  expect(open).toHaveBeenCalledWith('/var/run/fnb-worker-approval/request.json', 'r');
  expect(dispatchLocalFnbWorkerRollout).toHaveBeenCalledWith({ execute: false }, correlationId,
    `CONFIRM RUNBOOK EXECUTION: ${id}`, expect.objectContaining({ signature: 'synthetic-signature' }), expect.any(Object));
  expect(sendMessages).toHaveBeenCalledTimes(1); expect(postTeamsAlert).toHaveBeenCalledTimes(1);
  expect(closeFile).toHaveBeenCalledTimes(1); expect(closeSender).toHaveBeenCalledTimes(1); expect(closeBus).toHaveBeenCalledTimes(1);
  expect(JSON.stringify((process.stdout.write as jest.Mock).mock.calls)).not.toContain('synthetic-signature');
});
test.each(['other-runbook', 'other-correlation', 'extra-field', 'missing-confirmation'])('invalid packet %s never dispatches', async variant => {
  const value = packet();
  if (variant === 'other-runbook') value.approvalEnvelope.runbookId = 'RB-OTHER';
  if (variant === 'other-correlation') value.approvalEnvelope.correlationId = '11111111-1111-4111-8111-111111111111';
  if (variant === 'extra-field') Object.assign(value, { command: 'anything' });
  if (variant === 'missing-confirmation') value.confirmationPhrase = '';
  mockPacket(Buffer.from(JSON.stringify(value)));
  expect(await runFnbWorkerLocalRunner(env)).toBe(1);
  expect(dispatchLocalFnbWorkerRollout).not.toHaveBeenCalled();
  expect(sendMessages).toHaveBeenCalled(); expect(closeFile).toHaveBeenCalled();
});
test.each([70000, 100])('oversized or growing packet with reported size %s is refused', async size => {
  mockPacket(Buffer.alloc(70000, 120), size);
  await expect(readFnbWorkerApprovalPacket()).rejects.toThrow();
  expect(closeFile).toHaveBeenCalledTimes(1);
});
test('missing audit destination prevents dispatch', async () => {
  expect(await runFnbWorkerLocalRunner({ ...env, TEAMS_WEBHOOK_URL: undefined })).toBe(1);
  expect(open).not.toHaveBeenCalled(); expect(dispatchLocalFnbWorkerRollout).not.toHaveBeenCalled();
});
test('audit transport failure fails closed with redacted output', async () => {
  sendMessages.mockRejectedValue(new Error('private upstream detail'));
  expect(await runFnbWorkerLocalRunner(env)).toBe(1);
  expect(postTeamsAlert).toHaveBeenCalled(); expect(closeBus).toHaveBeenCalled();
  expect(JSON.stringify((process.stderr.write as jest.Mock).mock.calls)).not.toContain('private upstream detail');
});

test('public PNR transport binds separate credentials to the exact GET and refuses redirects', async () => {
  const network = jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}'));
  const config = loadFnbWorkerPreflight(env);
  await config.fetchImpl('https://pnr.korenet.cloud/api/v1/pnr/go-live/status', { method: 'GET' });
  const options = network.mock.calls[0][1]!;
  expect(new Headers(options.headers).get('authorization')).toBe('Bearer synthetic-fleet-bearer');
  expect(new Headers(options.headers).get('x-api-key')).toBe('synthetic-operations-key');
  expect(options.redirect).toBe('error');
  await expect(config.fetchImpl('https://other.korenet.cloud/api/v1/pnr/go-live/status', { method: 'GET' })).rejects.toThrow();
  await expect(config.fetchImpl('https://pnr.korenet.cloud/api/v1/pnr/go-live/status', { method: 'POST' })).rejects.toThrow();
  expect(network).toHaveBeenCalledTimes(1);
});

test.each([{ PNR_INGRESS_BEARER: undefined }, { PNR_PREFLIGHT_TOKEN: undefined },
  { PNR_PREFLIGHT_DISABLED: 'true' }, { PNR_PREFLIGHT_URL: 'https://other.korenet.cloud' },
  { PNR_PREFLIGHT_STATUS_PATH: '/other' }])('invalid public PNR configuration prevents dispatch %p', async override => {
  expect(await runFnbWorkerLocalRunner({ ...env, ...override })).toBe(1);
  expect(dispatchLocalFnbWorkerRollout).not.toHaveBeenCalled();
});
