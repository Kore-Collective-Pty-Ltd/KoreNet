import {
  dispatchMicrosoftFabricPostgresRolloutRunbook,
  MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID,
  type FabricHttpRunner,
  type FabricKubectlRunner,
} from './microsoftFabricPostgresRolloutRunbook';

const targetImage =
  'korenetsacr.azurecr.io/korenet/microsoftfabric-integration@sha256:c7d68ee0112459d945f7023256a0589e476f9d4ae497ea93caa5a002ef9415a0';
const rollbackImage =
  'korenetsacr.azurecr.io/korenet/microsoftfabric-integration@sha256:70dded373e4b5dec9d24b41cf633a13b59cf6b3967492b323d817ec1d456dffc';
const attestedRollbackTag =
  'korenetsacr.azurecr.io/korenet/microsoftfabric-integration:20260817-e2efinal';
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
    sourceCommit: 'ef53bdeadb8b4f54cf7ce7baee27c0ebd0df6f61',
    rollbackImage,
    rollbackOnFailure: true,
    verificationUrls: urls,
    executionIntentObject: {
      reason: 'Deploy the reviewed Azure PostgreSQL ledger reconciliation image',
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

test('rolls the exact Fabric deployment and verifies PostgreSQL ledger health', () => {
  const kube = kubectl(attestedRollbackTag);
  const result = dispatchMicrosoftFabricPostgresRolloutRunbook(
    'corr-success', MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID,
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
  ['image', { image: rollbackImage }],
  ['sourceCommit', { sourceCommit: '0'.repeat(40) }],
  ['rollbackImage', { rollbackImage: targetImage }],
  ['rollbackOnFailure', { rollbackOnFailure: false }],
  ['verificationUrls', { verificationUrls: [...urls].reverse() }],
  ['executionIntentObject', { executionIntentObject: null }],
])('rejects invalid %s before Kubernetes', (field, override) => {
  let calls = 0;
  const result = dispatchMicrosoftFabricPostgresRolloutRunbook(
    'corr-invalid', MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID,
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
  const result = dispatchMicrosoftFabricPostgresRolloutRunbook(
    'corr-dry', MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID,
    { ...parameters(), dryRun: true }, kube.runner, healthyHttp(),
  );
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(kube.calls).toHaveLength(1);
});

test('ledger mismatch rolls back the exact prior digest', () => {
  const kube = kubectl();
  const result = dispatchMicrosoftFabricPostgresRolloutRunbook(
    'corr-ledger', MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID,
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
  const result = dispatchMicrosoftFabricPostgresRolloutRunbook(
    'corr-unexpected', MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID,
    parameters(), kube.runner, healthyHttp(),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('refusing unexpected current image');
  expect(kube.setImages).toHaveLength(0);
});
