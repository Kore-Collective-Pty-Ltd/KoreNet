import fs from 'node:fs';
import path from 'node:path';
import { runAsyncProcess } from './asyncProcess';
import {
  DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
  dispatchDefaultAppKoreNetApiRolloutRunbook,
} from './defaultAppKoreNetApiRolloutRunbook';

const validIntent = {
  runbookId: DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
  requestedAction: 'DEPLOY_DEFAULT_APP_KORENET_API',
  verificationOnly: false,
};

jest.mock('./asyncProcess', () => ({ runAsyncProcess: jest.fn() }));

describe('default app KoreNet API rollout adapter', () => {
  beforeEach(() => {
    process.env['KORENET_ROLLOUT_HEALTH_PROBE_ATTEMPTS'] = '1';
    process.env['KORENET_ROLLOUT_HEALTH_PROBE_DELAY_MS'] = '0';
  });

  afterEach(() => {
    delete process.env['KORENET_ROLLOUT_HEALTH_PROBE_ATTEMPTS'];
    delete process.env['KORENET_ROLLOUT_HEALTH_PROBE_DELAY_MS'];
    jest.restoreAllMocks();
    jest.resetAllMocks();
  });

  const image = `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`;
  const rollbackImage = `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`;
  const deployment = (currentImage: string) => ({
    spec: { template: { spec: { containers: [{ name: 'korenet-api', image: currentImage }] } } },
  });
  const completed = (body: unknown = {}) => ({
    status: 'COMPLETED' as const, exitCode: 0, stdoutTail: JSON.stringify(body), stderrTail: '',
  });
  const readyPods = completed({ items: [{ status: {
    conditions: [{ type: 'Ready', status: 'True' }],
    containerStatuses: [{ name: 'korenet-api', ready: true, imageID: rollbackImage }],
  } }] });

  test('completes a healthy image-only rollout without touching env', async () => {
    const proc = jest.mocked(runAsyncProcess);
    proc.mockResolvedValue(completed());
    proc.mockResolvedValueOnce(readyPods)
      .mockResolvedValueOnce(completed(deployment(rollbackImage)))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed(deployment(image)));
    jest.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response('{}', { status: 200 }))
      .mockResolvedValueOnce(new Response('{}', { status: 200 }));

    const result = await dispatchDefaultAppKoreNetApiRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent, execute: true });

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).not.toContain('rollbackSet');
    expect(proc).toHaveBeenCalledTimes(6);
    const applyArgs = proc.mock.calls[3][1];
    const patch = JSON.parse(applyArgs[applyArgs.indexOf('--patch') + 1]);
    const container = patch.spec.template.spec.containers[0];
    expect(container).toEqual({ name: 'korenet-api', image });
    expect(container).not.toHaveProperty('env');
  });

  test('rolls back to the attested image when public health fails', async () => {
    const proc = jest.mocked(runAsyncProcess);
    proc.mockResolvedValue(completed());
    proc.mockResolvedValueOnce(readyPods)
      .mockResolvedValueOnce(completed(deployment(rollbackImage)))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed(deployment(image)));
    jest.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response('{}', { status: 200 }))
      .mockResolvedValueOnce(new Response('{}', { status: 503 }));

    const result = await dispatchDefaultAppKoreNetApiRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent, execute: true });

    expect(result.status).toBe('FAILED');
    expect(result.stdoutTail).toContain('rollbackRollout=COMPLETED');
    const verificationLine = result.stdoutTail.split('\n').find((line) => line.startsWith('verification='));
    expect(JSON.parse(verificationLine!.slice('verification='.length))).toEqual({
      rollout: 'COMPLETED', deploymentRead: 'COMPLETED', imageMatches: true,
      serviceHealth: 'COMPLETED', publicHealth: 'FAILED',
      rollbackSet: 'COMPLETED', rollbackRollout: 'COMPLETED',
    });
    expect(proc).toHaveBeenCalledTimes(8);
    const rollbackArgs = proc.mock.calls[6][1];
    expect(JSON.parse(rollbackArgs[rollbackArgs.indexOf('--patch') + 1]).spec.template.spec.containers[0].image).toBe(rollbackImage);
  });

  test('returns a dry-run plan without mutating when execute is not true', async () => {
    const proc = jest.mocked(runAsyncProcess);
    proc.mockResolvedValue(completed());
    proc.mockResolvedValueOnce(readyPods)
      .mockResolvedValueOnce(completed(deployment(rollbackImage)));

    const result = await dispatchDefaultAppKoreNetApiRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent });

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('"mode":"DRY_RUN"');
    expect(proc).toHaveBeenCalledTimes(2);
  });

  test('rejects floating images before accessing Kubernetes', async () => {
    const result = await dispatchDefaultAppKoreNetApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
      {
        image: 'korenetsacr.azurecr.io/korenet-api:latest',
        rollbackImage,
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects mismatched execution intent before accessing Kubernetes', async () => {
    const result = await dispatchDefaultAppKoreNetApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
      {
        image,
        rollbackImage,
        executionIntentObject: { ...validIntent, requestedAction: 'DEPLOY_OTHER_API' },
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject');
  });

  test('is restricted to the default/korenet-api deployment', () => {
    const source = fs.readFileSync(path.join(__dirname, 'defaultAppKoreNetApiRolloutRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

    expect(source).toContain("const NAMESPACE = 'default'");
    expect(source).toContain("const DEPLOYMENT = 'korenet-api'");
    expect(source).toContain("const CONTAINER = 'korenet-api'");
    expect(source).toContain("const SELECTOR = 'app=korenet-api'");
    expect(source).not.toContain('spawnSync');
    expect(source).not.toContain("'curl'");
    expect(source).not.toContain("parameters['namespace']");
    expect(source).not.toContain("parameters['deployment']");
    expect(source).toContain("'--dry-run=server'");
    expect(source).toContain('rollbackImage is not attested by a Ready target deployment pod');
    expect(source).toContain('http://korenet-api.default.svc.cluster.local:8080/health');
    expect(source).toContain('https://api.korenet.cloud/api/health');
    expect(index).toContain('runbookId: DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID');
    expect(index).toContain('dispatchDefaultAppKoreNetApiRolloutRunbook');
  });
});
