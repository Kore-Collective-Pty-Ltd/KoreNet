import {
  dispatchMicrosoftFabricMssqlRolloutRunbook,
  MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
  type FabricHttpRunner,
  type FabricKubectlRunner,
} from './microsoftFabricMssqlRolloutRunbook';

const targetImage =
  'korenetsacr.azurecr.io/korenet/microsoftfabric-integration@sha256:' + 'a'.repeat(64);
const rollbackImage =
  'korenetsacr.azurecr.io/korenet/microsoftfabric-integration@sha256:' + 'b'.repeat(64);
const urls = [
  'https://microsoftfabric-integration.korenet.cloud/health/live',
  'https://microsoftfabric-integration.korenet.cloud/health/ready',
  'https://microsoftfabric-integration.korenet.cloud/health/ledger',
];

function parameters(): Record<string, unknown> {
  return {
    namespace: 'korenet',
    deployment: 'korenet-akskoreneet-microsoftfabric-integration',
    container: 'microsoftfabric-integration',
    image: targetImage,
    sourceCommit: '444493d39ab82e17d925615d8d76376a65c35632',
    rollbackImage,
    rollbackOnFailure: true,
    verificationUrls: urls,
    executionIntentObject: {
      reason: 'Deploy the reviewed Azure SQL ledger reconciliation image',
      requestedBy: 'bryan-maiden',
      target: 'deployment/korenet/korenet-akskoreneet-microsoftfabric-integration',
      movesMoney: false,
    },
  };
}

function healthyHttp(): FabricHttpRunner {
  return (url) => {
    if (url.endsWith('/health/live')) {
      return { status: 0, stdout: JSON.stringify({ status: 'live', service: 'MicrosoftFabric.Integration.Module' }), stderr: '' };
    }
    if (url.endsWith('/health/ready')) {
      return { status: 0, stdout: JSON.stringify({ isHealthy: true, capacityState: 'Active', itemCount: 2 }), stderr: '' };
    }
    return {
      status: 0,
      stdout: JSON.stringify({
        verified: true,
        entryCount: 2,
        accountCount: 5,
        currencyMismatchCount: 0,
        latestBalanceMismatchCount: 0,
      }),
      stderr: '',
    };
  };
}

function kubectl(initialImage = rollbackImage): {
  runner: FabricKubectlRunner;
  calls: string[][];
  setImages: string[];
} {
  let image = initialImage;
  const calls: string[][] = [];
  const setImages: string[] = [];
  return {
    calls,
    setImages,
    runner: (args) => {
      calls.push(args);
      if (args.includes('get')) return { status: 0, stdout: image, stderr: '' };
      if (args.includes('set')) {
        image = (args.at(-1) ?? '').split('=', 2)[1] ?? '';
        setImages.push(image);
      }
      return { status: 0, stdout: 'ok', stderr: '' };
    },
  };
}

test('rolls the exact Fabric deployment and verifies Azure SQL ledger health', () => {
  const kube = kubectl();
  const result = dispatchMicrosoftFabricMssqlRolloutRunbook(
    'corr-success', MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
    parameters(), kube.runner, healthyHttp(),
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('APPLIED');
  expect(kube.calls).toContainEqual([
    '-n', 'korenet', 'set', 'image',
    'deployment/korenet-akskoreneet-microsoftfabric-integration',
    `microsoftfabric-integration=${targetImage}`,
  ]);
  expect(kube.calls.filter((call) => call.includes('get'))).toHaveLength(3);
});

test.each([
  ['namespace', { namespace: 'default' }],
  ['deployment', { deployment: 'other' }],
  ['container', { container: 'other' }],
  ['image', { image: 'korenetsacr.azurecr.io/korenet/microsoftfabric-integration:latest' }],
  ['image', { image: rollbackImage }],
  ['sourceCommit', { sourceCommit: 'not-a-commit' }],
  ['rollbackImage', { rollbackImage: 'other.registry.io/img@sha256:' + 'c'.repeat(64) }],
  ['rollbackImage', { rollbackImage: targetImage }],
  ['rollbackOnFailure', { rollbackOnFailure: false }],
  ['verificationUrls', { verificationUrls: [...urls].reverse() }],
  ['executionIntentObject', { executionIntentObject: null }],
])('rejects invalid %s before Kubernetes', (field, override) => {
  let calls = 0;
  const result = dispatchMicrosoftFabricMssqlRolloutRunbook(
    'corr-invalid', MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
    { ...parameters(), ...override },
    () => { calls += 1; return { status: 0, stdout: rollbackImage, stderr: '' }; },
    healthyHttp(),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain(String(field));
  expect(calls).toBe(0);
});

test('dry run reads only the current image', () => {
  const kube = kubectl();
  const result = dispatchMicrosoftFabricMssqlRolloutRunbook(
    'corr-dry', MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
    { ...parameters(), dryRun: true }, kube.runner, healthyHttp(),
  );
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(kube.calls).toHaveLength(1);
});

test('ledger mismatch rolls back the supplied prior digest', () => {
  const kube = kubectl();
  const result = dispatchMicrosoftFabricMssqlRolloutRunbook(
    'corr-ledger', MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
    parameters(), kube.runner,
    (url) => url.endsWith('/health/ledger')
      ? { status: 0, stdout: JSON.stringify({ verified: false, entryCount: 2, accountCount: 5, currencyMismatchCount: 0, latestBalanceMismatchCount: 1 }), stderr: '' }
      : healthyHttp()(url),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback succeeded');
  expect(kube.setImages).toEqual([targetImage, rollbackImage]);
});

test('rejects an unexpected live image without mutation', () => {
  const kube = kubectl('korenetsacr.azurecr.io/korenet/microsoftfabric-integration@sha256:' + '1'.repeat(64));
  const result = dispatchMicrosoftFabricMssqlRolloutRunbook(
    'corr-unexpected', MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
    parameters(), kube.runner, healthyHttp(),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('refusing unexpected current image');
  expect(kube.setImages).toHaveLength(0);
});
