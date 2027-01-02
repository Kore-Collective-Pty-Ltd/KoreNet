import { spawnSync } from 'node:child_process';
import {
  bobReadinessRunner,
  dispatchOmegaFinalRolloutRunbook,
  FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
  KORENET_API_ROLLOUT_RUNBOOK_ID,
  KORENET_NS_API_ROLLOUT_RUNBOOK_ID,
  KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID,
  MCP_BOB_ROLLOUT_RUNBOOK_ID,
  MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
  MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
  MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID,
  MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
  MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID,
  WATCHDOG_ROLLOUT_RUNBOOK_ID,
  WISE_PORTAL_ROLLOUT_RUNBOOK_ID,
  type CommandResult,
} from './omegaFinalRolloutRunbook';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));

const digest = (repo: string, value: string) =>
  `korenetsacr.azurecr.io/${repo}@sha256:${value.repeat(64)}`;

function parameters(runbookId: string, image: string, rollbackImage: string) {
  return {
    image,
    rollbackImage,
    sourceCommit: 'a'.repeat(40),
    rollbackOnFailure: true,
    executionIntentObject: {
      runbookId,
      requestedAction: runbookId === FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID
        ? 'ROLLOUT_FASTAPI_AUTONOMY_OMEGAFINAL'
        : runbookId === MCP_GITHUB_ROLLOUT_RUNBOOK_ID
          ? 'ROLLOUT_MCP_GITHUB'
          : runbookId === MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID
            ? 'ROLLOUT_MCP_SETTLEMENT'
            : runbookId === MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID
              ? 'ROLLOUT_MCP_SOVEREIGN_GATEWAY'
            : runbookId === MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID
              ? 'ROLLOUT_MCP_PAYMENTS'
            : runbookId === WATCHDOG_ROLLOUT_RUNBOOK_ID
              ? 'ROLLOUT_WATCHDOG'
              : runbookId === WISE_PORTAL_ROLLOUT_RUNBOOK_ID
                ? 'ROLLOUT_WISE_PORTAL'
                : runbookId === KORENET_API_ROLLOUT_RUNBOOK_ID
                  ? 'ROLLOUT_KORENET_API'
                  : runbookId === KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID
                    ? 'ROLLOUT_KORENET_AKSKORNEET_WISE'
                    : 'ROLLOUT_MCP_GOLIVE_SCOPE_REPAIR',
      verificationOnly: false,
      movesMoney: false,
    },
  };
}

function runnerFor(container: string, rollbackImage: string): (args: string[]) => CommandResult {
  return (args) => {
    if (args.includes('pods')) {
      return {
        status: 0,
        stdout: JSON.stringify({
          items: [{
            status: {
              conditions: [{ type: 'Ready', status: 'True' }],
              containerStatuses: [{
                name: container,
                ready: true,
                imageID: `docker-pullable://${rollbackImage}`,
              }],
            },
          }],
        }),
        stderr: '',
      };
    }
    if (args.includes('configmap') && args.includes('get')) {
      return { status: 0, stdout: 'api://korenet-api/.default', stderr: '' };
    }
    if (args.includes('deployment') && args.includes('get')) {
      return { status: 0, stdout: rollbackImage, stderr: '' };
    }
    return { status: 0, stdout: 'ok', stderr: '' };
  };
}

function bobHarness() {
  const image = digest('mcp/bob', 'a');
  const rollbackImage = digest('mcp/bob', 'b');
  let currentImage = rollbackImage;
  const request = { ...parameters(MCP_BOB_ROLLOUT_RUNBOOK_ID, image, rollbackImage), execute: true };
  request.executionIntentObject.requestedAction = 'ROLLOUT_MCP_BOB';
  const runner = jest.fn((args: string[]): CommandResult => {
    if (args.includes('set') && !args.includes('--dry-run=server')) {
      currentImage = args.find((arg) => arg.startsWith('mcp-bob='))!.slice('mcp-bob='.length);
    }
    return runnerFor('mcp-bob', currentImage)(args);
  });
  const http = jest.fn((): CommandResult => ({ status: 0, stdout: JSON.stringify({ status: 'ready', service: 'mcp-bob-server' }), stderr: '' }));
  const execute = (overrides: Record<string, unknown> = {}) => dispatchOmegaFinalRolloutRunbook(
    'corr', MCP_BOB_ROLLOUT_RUNBOOK_ID, { ...request, ...overrides }, runner, http,
  );
  return { image, rollbackImage, request, runner, http, execute };
}

describe('OmegaFinal exact-target rollouts', () => {
  test('blocks before any image write when baseline authentication fails', () => {
    const harness = bobHarness();
    harness.http.mockReturnValue({ status: 1, stdout: '', stderr: 'client certificate rejected' });
    expect(harness.execute().stderrTail).toContain('baseline Bob readiness failed');
    expect(harness.runner.mock.calls.some(([args]) => args.includes('set'))).toBe(false);
  });

  test('rolls back when rollout status fails', () => {
    const harness = bobHarness();
    const run = harness.runner.getMockImplementation()!;
    let firstRollout = true;
    harness.runner.mockImplementation((args) => {
      if (args.includes('rollout') && firstRollout) {
        firstRollout = false;
        return { status: 1, stdout: '', stderr: 'rollout timeout' };
      }
      return run(args);
    });
    expect(harness.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
  });

  test('rejects target pods that do not attest the requested image', () => {
    const harness = bobHarness();
    const run = harness.runner.getMockImplementation()!;
    let podReads = 0;
    harness.runner.mockImplementation((args) => {
      if (args.includes('pods') && ++podReads === 2) return { status: 0, stdout: '{"items":[]}', stderr: '' };
      return run(args);
    });
    expect(harness.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
  });

  test.each([
    { image: 'korenetsacr.azurecr.io/mcp/bob:latest' },
    { image: digest('mcp/github', 'a') },
    { rollbackImage: digest('mcp/github', 'b') },
    { rollbackOnFailure: false },
    { sourceCommit: 'main' },
    { execute: 'true' },
    { namespace: 'default' },
    { deployment: 'other' },
    { container: 'other' },
    { context: 'other' },
    { credentials: 'untrusted' },
    { executionIntentObject: { requestedAction: 'ROLLOUT_MCP_GITHUB' } },
  ])('rejects invalid Bob request without I/O: %j', (overrides) => {
    const harness = bobHarness();
    expect(harness.execute(overrides).status).toBe('FAILED');
    expect(harness.runner).not.toHaveBeenCalled();
    expect(harness.http).not.toHaveBeenCalled();
  });

  test('applies only the Bob image and verifies readiness and the running digest', () => {
    const harness = bobHarness();
    expect(harness.execute()).toMatchObject({ status: 'COMPLETED', exitCode: 0 });
    expect(harness.http).toHaveBeenCalledWith('https://mcp-bob.korenet.cloud/readyz');
    const writes = harness.runner.mock.calls.filter(([args]) => args.includes('set') && !args.includes('--dry-run=server'));
    expect(writes).toEqual([[['--context', 'akskoreneet', '-n', 'korenet-copilot', 'set', 'image', 'deployment/mcp-bob', `mcp-bob=${harness.image}`]]]);
    expect(harness.runner.mock.calls.filter(([args]) => args.includes('pods'))).toHaveLength(2);
  });

  test('targets only korenet/korenet-api for the korenet-namespace API rollout', () => {
    const rollbackImage = digest('korenet-api', 'a');
    const image = digest('korenet-api', 'b');
    const kubectl = jest.fn(runnerFor('korenet-api', rollbackImage));
    const result = dispatchOmegaFinalRolloutRunbook(
      'cid',
      KORENET_NS_API_ROLLOUT_RUNBOOK_ID,
      {
        ...parameters(KORENET_NS_API_ROLLOUT_RUNBOOK_ID, image, rollbackImage),
        executionIntentObject: {
          runbookId: KORENET_NS_API_ROLLOUT_RUNBOOK_ID,
          requestedAction: 'ROLLOUT_KORENET_NS_API',
          verificationOnly: false,
          movesMoney: false,
        },
      },
      kubectl,
    );
    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('DRY_RUN');
    const calls = kubectl.mock.calls.map(([args]) => args);
    expect(calls.every((args) => args.join(' ').startsWith('-n korenet '))).toBe(true);
    expect(calls[0]).toContain('app.kubernetes.io/name=korenet-api,app.kubernetes.io/instance=korenet-api');
    expect(calls.some((args) => args.includes('set') && !args.includes('--dry-run=server'))).toBe(false);
  });

  test.each(['{"items":[]}', 'invalid-json'])('rejects missing or malformed rollback attestation: %s', (stdout) => {
    const harness = bobHarness();
    harness.runner.mockReturnValueOnce({ status: 0, stdout, stderr: '' });
    expect(harness.execute().status).toBe('FAILED');
    expect(harness.runner).toHaveBeenCalledTimes(1);
  });

  test('rejects drifted current image before dry-run or mutation', () => {
    const harness = bobHarness();
    const run = harness.runner.getMockImplementation()!;
    harness.runner.mockImplementation((args) => args.includes('deployment') && args.includes('get')
      ? { status: 0, stdout: digest('mcp/bob', 'c'), stderr: '' } : run(args));
    expect(harness.execute().stderrTail).toContain('current image must match');
    expect(harness.runner.mock.calls.some(([args]) => args.includes('set'))).toBe(false);
  });

  test('stops at a rejected server-side dry-run', () => {
    const harness = bobHarness();
    const run = harness.runner.getMockImplementation()!;
    harness.runner.mockImplementation((args) => args.includes('--dry-run=server')
      ? { status: 1, stdout: '', stderr: 'forbidden' } : run(args));
    expect(harness.execute().stderrTail).toContain('dry-run failed');
    expect(harness.runner.mock.calls.some(([args]) => args.includes('set') && !args.includes('--dry-run=server'))).toBe(false);
  });

  test.each([
    '{"status":"healthy","service":"mcp-bob-server"}',
    '{"status":"ready","service":"other"}',
    'not-json',
  ])('rolls back and verifies recovery for invalid Bob readiness: %s', (stdout) => {
    const harness = bobHarness();
    harness.http.mockReturnValueOnce({ status: 0, stdout: '{"status":"ready","service":"mcp-bob-server"}', stderr: '' });
    harness.http.mockReturnValueOnce({ status: 0, stdout, stderr: '' });
    expect(harness.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
    expect(harness.http).toHaveBeenCalledTimes(3);
    expect(harness.runner.mock.calls.some(([args]) => args.includes(`mcp-bob=${harness.rollbackImage}`))).toBe(true);
  });

  test('recovers after an ambiguous image update response without retrying the target', () => {
    const harness = bobHarness();
    const run = harness.runner.getMockImplementation()!;
    harness.runner.mockImplementation((args) => {
      const response = run(args);
      return args.includes(`mcp-bob=${harness.image}`) && !args.includes('--dry-run=server')
        ? { status: null, stdout: '', stderr: 'connection lost after update' } : response;
    });
    expect(harness.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
    expect(harness.runner.mock.calls.filter(([args]) => args.includes(`mcp-bob=${harness.image}`) && !args.includes('--dry-run=server'))).toHaveLength(1);
  });

  test('reports failed rollback when the rollback command fails', () => {
    const harness = bobHarness();
    const run = harness.runner.getMockImplementation()!;
    harness.runner.mockImplementation((args) => args.includes(`mcp-bob=${harness.rollbackImage}`)
      ? { status: 1, stdout: '', stderr: 'rollback forbidden' } : run(args));
    harness.http.mockReturnValueOnce({ status: 0, stdout: '{"status":"ready","service":"mcp-bob-server"}', stderr: '' });
    harness.http.mockReturnValueOnce({ status: 1, stdout: '', stderr: 'unavailable' });
    expect(harness.execute()).toMatchObject({ status: 'FAILED', rollback: 'FAILED' });
  });

  test('reports failed rollback when restored readiness is still unavailable', () => {
    const harness = bobHarness();
    harness.http.mockReturnValue({ status: 1, stdout: '', stderr: 'unavailable' });
    harness.http.mockReturnValueOnce({ status: 0, stdout: '{"status":"ready","service":"mcp-bob-server"}', stderr: '' });
    expect(harness.execute()).toMatchObject({ status: 'FAILED', rollback: 'FAILED' });
  });

  test('accepts Bob image-only dry-run without touching credentials or configuration', () => {
    const runbookId = 'RB-MCP-BOB-ROLLOUT-001';
    const image = digest('mcp/bob', 'a');
    const rollbackImage = digest('mcp/bob', 'b');
    const request = parameters(runbookId, image, rollbackImage);
    request.executionIntentObject.requestedAction = 'ROLLOUT_MCP_BOB';
    const runner = jest.fn(runnerFor('mcp-bob', rollbackImage));
    const http = jest.fn(() => ({ status: 0, stdout: '{"status":"ready","service":"mcp-bob-server"}', stderr: '' }));
    const result = dispatchOmegaFinalRolloutRunbook('corr', runbookId, request, runner, http);
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ mode: 'DRY_RUN', deployment: 'mcp-bob', namespace: 'korenet-copilot' });
    expect(runner.mock.calls.every(([args]) => args[0] === '--context' && args[1] === 'akskoreneet' && args[2] === '-n' && args[3] === 'korenet-copilot')).toBe(true);
    expect(runner.mock.calls.some(([args]) => args.includes('secret') || args.includes('configmap'))).toBe(false);
    expect(runner.mock.calls.filter(([args]) => args.includes('set')).every(([args]) => args.includes('--dry-run=server'))).toBe(true);
    expect(http).toHaveBeenCalledTimes(1);
  });

  test.each([
    [
      FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
      'korenet/korenet-infrastructure-fastapi',
      'korenet-infrastructure-fastapi',
    ],
    [MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, 'mcp/golive', 'mcp-golive'],
    [MCP_GITHUB_ROLLOUT_RUNBOOK_ID, 'mcp/github', 'mcp-github'],
    [MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID, 'mcp/settlement', 'mcp-settlement'],
    [MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID, 'mcp/sovereign-gateway', 'mcp-sovereign-gateway'],
    [MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID, 'mcp/payments', 'mcp-payments'],
    [WATCHDOG_ROLLOUT_RUNBOOK_ID, 'watchdog', 'watchdog'],
    [WISE_PORTAL_ROLLOUT_RUNBOOK_ID, 'wise-portal', 'wise'],
    [KORENET_API_ROLLOUT_RUNBOOK_ID, 'korenet-api', 'korenet-api'],
    [KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID, 'wise-portal', 'wise'],
  ])('accepts a valid immutable dry-run for %s', (runbookId, repo, container) => {
    const image = digest(repo, 'a');
    const rollbackImage = digest(repo, 'b');
    const http: (url: string) => CommandResult = () => ({
      status: 0,
      stdout: '{"status":"ready","service":"wise-portal"}',
      stderr: '',
    });
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      runbookId,
      parameters(runbookId, image, rollbackImage),
      runnerFor(container, rollbackImage),
      http,
    );
    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('DRY_RUN');
  });

  test('rejects floating FastAPI images before Kubernetes mutation', () => {
    const rollbackImage = digest('korenet/korenet-infrastructure-fastapi', 'b');
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
      parameters(
        FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
        'korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:latest',
        rollbackImage,
      ),
      runnerFor('korenet-infrastructure-fastapi', rollbackImage),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects caller-controlled target fields', () => {
    const image = digest('mcp/golive', 'a');
    const rollbackImage = digest('mcp/golive', 'b');
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
      { ...parameters(MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, image, rollbackImage), namespace: 'default' },
      runnerFor('mcp-golive', rollbackImage),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('fixed by the runbook');
  });

  test('accepts a tagged live spec when a Ready pod attests the rollback digest', () => {
    const image = digest('mcp/golive', 'a');
    const rollbackImage = digest('mcp/golive', 'b');
    const base = runnerFor('mcp-golive', rollbackImage);
    const runner = (args: string[]) => {
      if (args.includes('deployment') && args.includes('get')) {
        return {
          status: 0,
          stdout: 'korenetsacr.azurecr.io/mcp/golive:20260719-showerr-fix',
          stderr: '',
        };
      }
      return base(args);
    };
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
      parameters(MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, image, rollbackImage),
      runner,
    );
    expect(result.status).toBe('COMPLETED');
  });

  test('rolls back image and scope after mcp-golive health failure', () => {
    const image = digest('mcp/golive', 'a');
    const rollbackImage = digest('mcp/golive', 'b');
    const calls: string[][] = [];
    const base = runnerFor('mcp-golive', rollbackImage);
    const runner = (args: string[]) => {
      calls.push(args);
      return base(args);
    };
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
      { ...parameters(MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, image, rollbackImage), execute: true },
      runner,
      () => ({ status: 1, stdout: '', stderr: 'health failed' }),
    );
    expect(result.status).toBe('FAILED');
    expect(calls.some((args) => args.includes(`${'mcp-golive'}=${rollbackImage}`))).toBe(true);
    expect(calls.filter((args) => args.includes('configmap') && args.includes('patch')).length).toBeGreaterThanOrEqual(3);
  });

  test('rolls back GitHub MCP when authenticated readiness fails', () => {
    const image = digest('mcp/github', 'a');
    const rollbackImage = digest('mcp/github', 'b');
    const calls: string[][] = [];
    const base = runnerFor('mcp-github', rollbackImage);
    const runner = (args: string[]) => {
      calls.push(args);
      return base(args);
    };
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
      { ...parameters(MCP_GITHUB_ROLLOUT_RUNBOOK_ID, image, rollbackImage), execute: true },
      runner,
      () => ({
        status: 0,
        stdout: JSON.stringify({ status: 'not ready', githubAppAuthenticated: false }),
        stderr: '',
      }),
    );
    expect(result.status).toBe('FAILED');
    expect(calls.some((args) => args.includes(`mcp-github=${rollbackImage}`))).toBe(true);
  });
});

describe('Bob readiness mTLS transport', () => {
  const settings = ['BOB_ROLLOUT_CLIENT_CERT_FILE', 'BOB_ROLLOUT_CLIENT_KEY_FILE', 'BOB_ROLLOUT_CA_FILE'];
  let original: Array<string | undefined>;
  beforeEach(() => {
    original = settings.map((name) => process.env[name]);
    for (const name of settings) delete process.env[name];
    jest.mocked(spawnSync).mockReset();
  });
  afterEach(() => {
    settings.forEach((name, position) => {
      const value = original[position];
      if (value === undefined) delete process.env[name];
      else process.env[name] = value;
    });
  });

  test('refuses absent file settings without launching curl', () => {
    expect(bobReadinessRunner('https://mcp-bob.korenet.cloud/readyz').status).toBe(1);
    expect(spawnSync).not.toHaveBeenCalled();
  });

  test('uses fixed-host TLS1.3, certificate and CA files with no insecure or redirect flag', () => {
    settings.forEach((name, position) => { process.env[name] = `/mounted/test-${position}.pem`; });
    jest.mocked(spawnSync).mockReturnValue({ pid: 1, output: [], status: 0, signal: null, stdout: '{"status":"ready"}', stderr: '' });
    expect(bobReadinessRunner('https://mcp-bob.korenet.cloud/readyz').status).toBe(0);
    expect(spawnSync).toHaveBeenCalledWith('curl', [
      '--fail', '--silent', '--show-error', '--max-time', '20', '--tlsv1.3',
      '--cert', '/mounted/test-0.pem', '--key', '/mounted/test-1.pem', '--cacert', '/mounted/test-2.pem',
      'https://mcp-bob.korenet.cloud/readyz',
    ], expect.objectContaining({ timeout: 25_000 }));
    expect(bobReadinessRunner('https://other.example/readyz').status).toBe(1);
    expect(spawnSync).toHaveBeenCalledTimes(1);
  });
});
