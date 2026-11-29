import fs from 'node:fs';
import path from 'node:path';
import { runAsyncProcess } from './asyncProcess';
import {
  UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
  dispatchUniversalSettlementRolloutRunbook,
} from './universalSettlementRolloutRunbook';

const validIntent = {
  runbookId: UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
  requestedAction: 'DEPLOY_UNIVERSAL_SETTLEMENT',
  verificationOnly: false,
};

jest.mock('./asyncProcess', () => ({ runAsyncProcess: jest.fn() }));

describe('universal-settlement rollout adapter', () => {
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
    spec: { template: { spec: { containers: [{ name: 'universal-settlement', image: currentImage }] } } },
  });
  const completed = (body: unknown = {}) => ({
    status: 'COMPLETED' as const, exitCode: 0, stdoutTail: JSON.stringify(body), stderrTail: '',
  });
  const readyPods = completed({ items: [{ status: {
    conditions: [{ type: 'Ready', status: 'True' }],
    containerStatuses: [{ name: 'universal-settlement', ready: true, imageID: rollbackImage }],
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
      .mockResolvedValueOnce(new Response('{}', { status: 200 }));

    const result = await dispatchUniversalSettlementRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID}`,
      UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent, execute: true });

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).not.toContain('rollbackSet');
    expect(proc).toHaveBeenCalledTimes(6);
    const applyArgs = proc.mock.calls[3][1];
    const patch = JSON.parse(applyArgs[applyArgs.indexOf('--patch') + 1]);
    const container = patch.spec.template.spec.containers[0];
    expect(container).toEqual({ name: 'universal-settlement', image });
    expect(container).not.toHaveProperty('env');
  });

  test('defaults to the korenet namespace and honors an allowlisted namespace', async () => {
    const proc = jest.mocked(runAsyncProcess);
    proc.mockResolvedValue(completed());
    proc.mockResolvedValueOnce(readyPods)
      .mockResolvedValueOnce(completed(deployment(rollbackImage)));

    const result = await dispatchUniversalSettlementRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID}`,
      UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent, namespace: 'default' });

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('"namespace":"default"');
    expect(proc.mock.calls[0][1]).toEqual(
      expect.arrayContaining(['-n', 'default', 'get', 'pods']));
  });

  test('rolls back to the attested image when service health fails', async () => {
    const proc = jest.mocked(runAsyncProcess);
    proc.mockResolvedValue(completed());
    proc.mockResolvedValueOnce(readyPods)
      .mockResolvedValueOnce(completed(deployment(rollbackImage)))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed(deployment(image)));
    jest.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response('{}', { status: 503 }));

    const result = await dispatchUniversalSettlementRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID}`,
      UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent, execute: true });

    expect(result.status).toBe('FAILED');
    expect(result.stdoutTail).toContain('rollbackRollout=COMPLETED');
    const verificationLine = result.stdoutTail.split('\n').find((line) => line.startsWith('verification='));
    expect(JSON.parse(verificationLine!.slice('verification='.length))).toEqual({
      rollout: 'COMPLETED', deploymentRead: 'COMPLETED', imageMatches: true,
      serviceHealth: 'FAILED',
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

    const result = await dispatchUniversalSettlementRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID}`,
      UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent });

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('"mode":"DRY_RUN"');
    expect(result.stdoutTail).toContain('"namespace":"korenet"');
    expect(proc).toHaveBeenCalledTimes(2);
  });

  test('rejects floating images before accessing Kubernetes', async () => {
    const result = await dispatchUniversalSettlementRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID}`,
      UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
      {
        image: 'korenetsacr.azurecr.io/korenet-api:latest',
        rollbackImage,
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects namespaces outside the allowlist before accessing Kubernetes', async () => {
    const result = await dispatchUniversalSettlementRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID}`,
      UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
      {
        image,
        rollbackImage,
        namespace: 'kube-system',
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('namespace');
  });

  test('rejects mismatched execution intent before accessing Kubernetes', async () => {
    const result = await dispatchUniversalSettlementRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID}`,
      UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
      {
        image,
        rollbackImage,
        executionIntentObject: { ...validIntent, requestedAction: 'DEPLOY_OTHER' },
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject');
  });

  test('is restricted to the universal-settlement deployment', () => {
    const source = fs.readFileSync(path.join(__dirname, 'universalSettlementRolloutRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

    expect(source).toContain("const DEPLOYMENT = 'universal-settlement'");
    expect(source).toContain("const CONTAINER = 'universal-settlement'");
    expect(source).toContain("const SELECTOR = 'app.kubernetes.io/name=universal-settlement'");
    expect(source).not.toContain('spawnSync');
    expect(source).not.toContain("'curl'");
    expect(source).toContain("'--dry-run=server'");
    expect(source).toContain('rollbackImage is not attested by a Ready target deployment pod');
    expect(source).toContain('http://universal-settlement.');
    expect(source).toContain('.svc.cluster.local:8080/health');
    expect(index).toContain('runbookId: UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID');
    expect(index).toContain('dispatchUniversalSettlementRolloutRunbook');
  });
});
