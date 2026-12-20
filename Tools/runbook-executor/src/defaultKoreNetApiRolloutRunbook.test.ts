import fs from 'node:fs';
import path from 'node:path';
import { runAsyncProcess } from './asyncProcess';
import {
  DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
  dispatchDefaultKoreNetApiRolloutRunbook,
} from './defaultKoreNetApiRolloutRunbook';

const validIntent = {
  runbookId: DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
  requestedAction: 'DEPLOY_DEFAULT_KORENET_API',
  verificationOnly: false,
};

jest.mock('./asyncProcess', () => ({ runAsyncProcess: jest.fn() }));

describe('default KoreNet API rollout adapter', () => {
  beforeEach(() => {
    // These cases assert single-probe verdicts; retry behaviour has its own test below.
    process.env['KORENET_ROLLOUT_HEALTH_PROBE_ATTEMPTS'] = '1';
    process.env['KORENET_ROLLOUT_HEALTH_PROBE_DELAY_MS'] = '0';
  });

  afterEach(() => {
    delete process.env['KORENET_ROLLOUT_HEALTH_PROBE_ATTEMPTS'];
    delete process.env['KORENET_ROLLOUT_HEALTH_PROBE_DELAY_MS'];
    jest.restoreAllMocks();
    jest.resetAllMocks();
  });

  test.each(['service', 'public', 'bindings', 'dns', 'refused', 'aggregate', 'unsafe'])('reports nonzero failure after successful rollout when %s verification fails', async (failure) => {
    const image = `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`;
    const rollbackImage = `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`;
    const env = ['FNB__TreasuryAccountId', 'FNB__CorporateAccountId'].map((name) => ({
      name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: name } },
    }));
    const deployment = (currentImage: string, bindings = env) => ({
      spec: { template: { spec: { containers: [{ name: 'korenet-korenet-api', image: currentImage, env: bindings }] } } },
    });
    const completed = (body: unknown = {}) => ({ status: 'COMPLETED' as const, exitCode: 0, stdoutTail: JSON.stringify(body), stderrTail: '' });
    const process = jest.mocked(runAsyncProcess);
    process.mockResolvedValue(completed());
    process.mockResolvedValueOnce(completed({ items: [{ status: {
      conditions: [{ type: 'Ready', status: 'True' }],
      containerStatuses: [{ name: 'korenet-korenet-api', ready: true, imageID: rollbackImage }],
    } }] }))
      .mockResolvedValueOnce(completed(deployment(rollbackImage)))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed(deployment(image, failure === 'bindings' ? [] : env)));
    const networkCodes: Record<string, string> = { dns: 'ENOTFOUND', refused: 'ECONNREFUSED', aggregate: 'ENETUNREACH', unsafe: 'FETCH_FAILED' };
    const networkFailure = Object.hasOwn(networkCodes, failure);
    const fetchMock = jest.spyOn(globalThis, 'fetch');
    if (networkFailure) {
      const cause = failure === 'aggregate'
        ? new AggregateError([Object.assign(new Error('private upstream data'), { code: 'ENETUNREACH' })])
        : Object.assign(new Error('private upstream data'), { code: failure === 'unsafe' ? 'credential-bearing-value' : networkCodes[failure] });
      fetchMock.mockRejectedValueOnce(new TypeError('private URL or token', { cause }));
    } else {
      fetchMock.mockResolvedValueOnce(new Response('{}', { status: failure === 'service' ? 503 : 200 }));
    }
    fetchMock.mockResolvedValueOnce(new Response('{}', { status: failure === 'public' ? 503 : 200 }));

    const result = await dispatchDefaultKoreNetApiRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent, execute: true });

    expect(result.status).toBe('FAILED');
    expect(result.exitCode).toBe(1);
    expect(result.stdoutTail).toContain('rollbackRollout=COMPLETED');
    const verificationLine = result.stdoutTail.split('\n').find((line) => line.startsWith('verification='));
    expect(JSON.parse(verificationLine!.slice('verification='.length))).toEqual({
      rollout: 'COMPLETED', deploymentRead: 'COMPLETED', imageMatches: true,
      bindingsVerified: failure !== 'bindings',
      serviceHealth: failure === 'service' || networkFailure ? 'FAILED' : 'COMPLETED',
      publicHealth: failure === 'public' ? 'FAILED' : 'COMPLETED',
      rollbackSet: 'COMPLETED', rollbackRollout: 'COMPLETED',
    });
    expect(process).toHaveBeenCalledTimes(8);
    if (networkFailure) {
      expect(result.stderrTail).toContain(`HTTP_PROBE_FAILED code=${networkCodes[failure]}`);
      expect(JSON.stringify(result)).not.toMatch(/private upstream data|private URL or token|credential-bearing-value/);
    }
    const rollbackArgs = process.mock.calls[6][1];
    expect(JSON.parse(rollbackArgs[rollbackArgs.indexOf('--patch') + 1]).spec.template.spec.containers[0].image).toBe(rollbackImage);
  });

  test('completes without rollback when a health endpoint blips then settles', async () => {
    process.env['KORENET_ROLLOUT_HEALTH_PROBE_ATTEMPTS'] = '3';
    const image = `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`;
    const rollbackImage = `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`;
    const env = ['FNB__TreasuryAccountId', 'FNB__CorporateAccountId'].map((name) => ({
      name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: name } },
    }));
    const completed = (body: unknown = {}) => ({ status: 'COMPLETED' as const, exitCode: 0, stdoutTail: JSON.stringify(body), stderrTail: '' });
    const proc = jest.mocked(runAsyncProcess);
    proc.mockResolvedValue(completed());
    proc.mockResolvedValueOnce(completed({ items: [{ status: {
      conditions: [{ type: 'Ready', status: 'True' }],
      containerStatuses: [{ name: 'korenet-korenet-api', ready: true, imageID: rollbackImage }],
    } }] }))
      .mockResolvedValueOnce(completed({ spec: { template: { spec: { containers: [{ name: 'korenet-korenet-api', image: rollbackImage, env }] } } } }))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed({ spec: { template: { spec: { containers: [{ name: 'korenet-korenet-api', image, env }] } } } }));
    jest.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response('{}', { status: 503 }))
      .mockResolvedValueOnce(new Response('{}', { status: 200 }))
      .mockResolvedValueOnce(new Response('{}', { status: 200 }));

    const result = await dispatchDefaultKoreNetApiRolloutRunbook('corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: validIntent, execute: true });

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).not.toContain('rollbackSet');
    // 6 setup/apply calls only -- no rollback patch or rollback rollout status.
    expect(proc).toHaveBeenCalledTimes(6);
  });

  test('rejects floating images before accessing Kubernetes', async () => {
    const result = await dispatchDefaultKoreNetApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
      {
        image: 'korenetsacr.azurecr.io/korenet-api:latest',
        rollbackImage: `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`,
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects mismatched execution intent before accessing Kubernetes', async () => {
    const result = await dispatchDefaultKoreNetApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
      {
        image: `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`,
        rollbackImage: `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`,
        executionIntentObject: { ...validIntent, requestedAction: 'DEPLOY_OTHER_API' },
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject');
  });

  test('is restricted to the default KoreNet API deployment', () => {
    const source = fs.readFileSync(path.join(__dirname, 'defaultKoreNetApiRolloutRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

    expect(source).toContain("const NAMESPACE = 'default'");
    expect(source).toContain("const DEPLOYMENT = 'korenet-korenet-api'");
    expect(source).toContain("const CONTAINER = 'korenet-korenet-api'");
    expect(source).toContain("const SELECTOR = 'app.kubernetes.io/instance=korenet,app.kubernetes.io/name=korenet-api'");
    expect(source).toContain("import { runAsyncProcess } from './asyncProcess'");
    expect(source).not.toContain('spawnSync');
    expect(source).toContain('await fetch(url, { signal: AbortSignal.timeout(20_000) })');
    expect(source).not.toContain("'curl'");
    expect(source).toContain('rollbackImage, CONTAINER');
    expect(source).toContain('1_000_000');
    expect(source).not.toContain("parameters['namespace']");
    expect(source).not.toContain("parameters['deployment']");
    expect(source).toContain("'--dry-run=server'");
    expect(source).toContain('rollbackImage is not attested by a Ready target deployment pod');
    expect(source).toContain('http://korenet-korenet-api.default.svc.cluster.local:8080/health');
    expect(source).toContain('https://api.korenet.cloud/health/ready');
    expect(source).toContain("const FNB_ACCOUNT_BINDINGS = ['FNB__TreasuryAccountId', 'FNB__CorporateAccountId']");
    expect(source).toContain("secretKeyRef: { name: 'korenet-secrets', key: name }");
    expect(source).toContain("{ name, $patch: 'delete' }");
    expect(source).toContain('bindingsVerified');
    expect(source).toContain("'--type=strategic', '--patch', rollbackPatch");
    expect(index).toContain('runbookId: DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID');
    expect(index).toContain("requiredParams: ['image', 'rollbackImage', 'executionIntentObject']");
  });
});
