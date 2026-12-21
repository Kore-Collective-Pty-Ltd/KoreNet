import { spawnSync } from 'node:child_process';
import { PCF_SERVICE_CREATE_RUNBOOK_ID as id, dispatchPcfServiceCreateRunbook as dispatch } from './pcfServiceCreateRunbook';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
const spawn = spawnSync as jest.Mock;
const correlationId = '73e9ca80-3b93-4de2-8774-dd3ec9098302';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${id}`;
const params = {
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
  executionIntentObject: {
    runbookId: id, requestedAction: 'CREATE_PCF_SERVICE', movesMoney: false,
    enablesPaymentRails: false, changesPermissions: false, changesSecrets: false,
  },
};
const ok = (value: unknown = '') => ({ status: 0, stdout: typeof value === 'string' ? value : JSON.stringify(value), stderr: '' });
const missing = { status: 1, stdout: '', stderr: 'NotFound' };
const template = { spec: { containers: [{ name: 'payment-confirmation-fabric', image: 'korenetsacr.azurecr.io/pcf@sha256:abc' }] } };
const serviceSpec = { selector: { app: 'payment-confirmation-fabric' }, ports: [{ port: 80, targetPort: 8080, protocol: 'TCP' }] };
const meta = { name: 'payment-confirmation-fabric', namespace: 'default' };
const liveDeployment = { kind: 'Deployment', metadata: meta, spec: { template } };
const liveService = { kind: 'Service', metadata: meta, spec: { ...serviceSpec, clusterIP: '10.0.0.10' } };
const rendered = (deploymentTemplate: unknown = template, service: unknown = serviceSpec) => ({
  kind: 'List',
  items: [
    { kind: 'Deployment', metadata: meta, spec: { template: deploymentTemplate } },
    { kind: 'Service', metadata: meta, spec: service },
  ],
});

beforeEach(() => spawn.mockReset());

test('rerun against an identical existing Deployment + Service from a multi-object manifest is a no-op', () => {
  spawn.mockReturnValueOnce(ok(liveDeployment)).mockReturnValueOnce(ok(rendered())).mockReturnValueOnce(ok(liveService));
  const result = dispatch(correlationId, phrase, id, { ...params, execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('dry-run validated');
  expect(spawn).toHaveBeenCalledTimes(3);
  expect(spawn.mock.calls.some((call) => call[1].includes('apply') && !call[1].includes('--dry-run=server'))).toBe(false);
});

test('a drifted Deployment pod template in the List refuses to overwrite', () => {
  const drifted = { spec: { containers: [{ name: 'payment-confirmation-fabric', image: 'other' }] } };
  spawn.mockReturnValueOnce(ok(liveDeployment)).mockReturnValueOnce(ok(rendered(drifted)));
  const result = dispatch(correlationId, phrase, id, params);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('differing pod template');
});

test('an existing Deployment without its Service is a partial install and fails closed', () => {
  spawn.mockReturnValueOnce(ok(liveDeployment)).mockReturnValueOnce(ok(rendered())).mockReturnValueOnce(missing);
  const result = dispatch(correlationId, phrase, id, params);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('Service is missing');
});

test('a drifted Service selector or ports fails closed', () => {
  spawn.mockReturnValueOnce(ok(liveDeployment))
    .mockReturnValueOnce(ok(rendered(template, { ...serviceSpec, ports: [{ port: 81, targetPort: 8080, protocol: 'TCP' }] })))
    .mockReturnValueOnce(ok(liveService));
  const result = dispatch(correlationId, phrase, id, params);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('Service already exists with differing');
});

test('a dry-run render missing the Deployment or Service fails closed', () => {
  spawn.mockReturnValueOnce(ok(liveDeployment)).mockReturnValueOnce(ok({ kind: 'List', items: [rendered().items[1]] }));
  const result = dispatch(correlationId, phrase, id, params);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('expected Deployment and Service');
});

test('first install dry-runs then applies and waits for rollout when executed', () => {
  spawn.mockReturnValueOnce(missing).mockReturnValueOnce(ok()).mockReturnValueOnce(ok()).mockReturnValueOnce(ok());
  const result = dispatch(correlationId, phrase, id, { ...params, execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('apply executed');
  expect(spawn.mock.calls[0][1].slice(0, 4)).toEqual(['--context', 'akskoreneet', '-n', 'default']);
});
