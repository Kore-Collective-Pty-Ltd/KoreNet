import {
  dispatchNcdPortalRolloutRunbook,
  NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
  type NcdPortalHttpRunner,
  type NcdPortalKubectlRunner,
} from './ncdPortalRolloutRunbook';

const commit = '1'.repeat(40);
const targetImage = `korenetsacr.azurecr.io/korenet/ncd-portal:${commit}`;
const digestImage = `korenetsacr.azurecr.io/korenet/ncd-portal@sha256:${'a'.repeat(64)}`;
const rollbackImage =
  'korenetsacr.azurecr.io/korenet/ncd-portal:7473178e36a43a7fda640132d061dc1b762b8615';
const parameters = {
  namespace: 'default',
  statefulSet: 'ncd-portal',
  container: 'ncd-portal',
  image: targetImage,
  sourceCommit: commit,
  rollbackImage,
  rollbackOnFailure: true,
  verificationUrls: [
    'https://ncd.korenet.cloud/health',
    'https://ncd.korenet.cloud/ready',
  ],
  executionIntentObject: {
    reason: 'Roll out the approved NCD Portal image',
    requestedBy: 'release-operator',
    target: 'statefulset/default/ncd-portal',
  },
};

function successfulHttp(calls: string[] = []): NcdPortalHttpRunner {
  return (url) => {
    calls.push(url);
    if (url.endsWith('/health')) {
      return {
        status: 0,
        stdout: JSON.stringify({
          status: 'healthy',
          serviceName: 'ncd-portal---ncd-korenet-cloud',
        }),
        stderr: '',
      };
    }
    return {
      status: 0,
      stdout: JSON.stringify({ status: 'ready', migration_ok: true, registry_instruments: 1 }),
      stderr: '',
    };
  };
}

function successfulKubectl(initialImage = rollbackImage): {
  runner: NcdPortalKubectlRunner;
  calls: string[][];
} {
  let currentImage = initialImage;
  const calls: string[][] = [];
  const runner: NcdPortalKubectlRunner = (args) => {
    calls.push(args);
    expect(args).not.toContain('env');
    if (args.includes('get')) return { status: 0, stdout: currentImage, stderr: '' };
    if (args.includes('set') && args.includes('image')) {
      currentImage = (args.at(-1) ?? '').split('=', 2)[1] ?? '';
      return { status: 0, stdout: `image set to ${currentImage}`, stderr: '' };
    }
    return { status: 0, stdout: 'rollout complete', stderr: '' };
  };
  return { runner, calls };
}

test('applies and verifies the exact NCD Portal StatefulSet rollout', () => {
  const kubectl = successfulKubectl();

  const result = dispatchNcdPortalRolloutRunbook(
    'corr-success',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    parameters,
    kubectl.runner,
    successfulHttp(),
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('corr-success');
  expect(result.stdoutTail).toContain('APPLIED');
  expect(kubectl.calls).toContainEqual([
    '-n', 'default', 'set', 'image', 'statefulset/ncd-portal', `ncd-portal=${targetImage}`,
  ]);
  expect(kubectl.calls).toContainEqual([
    '-n', 'default', 'rollout', 'status', 'statefulset/ncd-portal', '--timeout=600s',
  ]);
});

test('accepts a digest-addressed target image', () => {
  const kubectl = successfulKubectl();
  const result = dispatchNcdPortalRolloutRunbook(
    'corr-digest',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...parameters, image: digestImage },
    kubectl.runner,
    successfulHttp(),
  );

  expect(result.status).toBe('COMPLETED');
  expect(kubectl.calls).toContainEqual([
    '-n', 'default', 'set', 'image', 'statefulset/ncd-portal',
    `ncd-portal=${digestImage}`,
  ]);
});

test('accepts a digest-addressed rollback image', () => {
  const kubectl = successfulKubectl(digestImage);
  const result = dispatchNcdPortalRolloutRunbook(
    'corr-digest-rollback',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...parameters, rollbackImage: digestImage },
    kubectl.runner,
    successfulHttp(),
  );

  expect(result.status).toBe('COMPLETED');
});

test('still requires a 40-hex sourceCommit when the image is a digest', () => {
  const result = dispatchNcdPortalRolloutRunbook(
    'corr-digest-nocommit',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...parameters, image: digestImage, sourceCommit: 'not-a-commit' },
    () => ({ status: 0, stdout: rollbackImage, stderr: '' }),
    successfulHttp(),
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('sourceCommit');
});

test.each([
  ['namespace', { namespace: 'other' }],
  ['statefulSet', { statefulSet: 'other' }],
  ['container', { container: 'other' }],
  ['image', { image: `korenetsacr.azurecr.io/korenet/ncd-portal:${'A'.repeat(40)}` }],
  // A hand-cut tag is still refused; widening admitted digests only.
  ['image', { image: 'korenetsacr.azurecr.io/korenet/ncd-portal:cins-isin-fix-20260913' }],
  ['image', { image: `korenetsacr.azurecr.io/korenet/ncd-portal@sha256:${'g'.repeat(64)}` }],
  ['sourceCommit', { sourceCommit: '2'.repeat(40) }],
  ['rollbackImage', { rollbackImage: targetImage }],
  ['rollbackImage', { rollbackImage: 'korenetsacr.azurecr.io/korenet/ncd-portal:latest' }],
  ['rollbackImage', { rollbackImage: null }],
  ['rollbackOnFailure', { rollbackOnFailure: false }],
  ['verificationUrls', { verificationUrls: [...parameters.verificationUrls].reverse() }],
  ['executionIntentObject', { executionIntentObject: null }],
])('rejects invalid %s before any kubectl call', (field, override) => {
  let calls = 0;
  const runner: NcdPortalKubectlRunner = () => {
    calls += 1;
    return { status: 0, stdout: rollbackImage, stderr: '' };
  };

  const result = dispatchNcdPortalRolloutRunbook(
    'corr-reject',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...parameters, ...override },
    runner,
    successfulHttp(),
  );

  expect(result.status).toBe('FAILED');
  if (field === 'executionIntentObject') {
    expect(result.stderrTail).toBe('executionIntentObject must be a separate object');
  } else {
    expect(result.stderrTail).toContain(field);
  }
  expect(calls).toBe(0);
});

test('dry run performs only the current-image read', () => {
  const kubectl = successfulKubectl();
  let httpCalls = 0;

  const result = dispatchNcdPortalRolloutRunbook(
    'corr-dry-run',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...parameters, dry_run: true },
    kubectl.runner,
    () => {
      httpCalls += 1;
      return { status: 0, stdout: '{}', stderr: '' };
    },
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(kubectl.calls).toHaveLength(1);
  expect(kubectl.calls[0]).toContain('get');
  expect(httpCalls).toBe(0);
});

test('idempotent target still verifies rollout and both public endpoints', () => {
  const kubectl = successfulKubectl(targetImage);
  const httpCalls: string[] = [];

  const result = dispatchNcdPortalRolloutRunbook(
    'corr-idempotent',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    parameters,
    kubectl.runner,
    successfulHttp(httpCalls),
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('IDEMPOTENT');
  expect(kubectl.calls.some((call) => call.includes('set') && call.includes('image'))).toBe(false);
  expect(kubectl.calls.some((call) => call.includes('set'))).toBe(false);
  expect(kubectl.calls.some((call) => call.includes('rollout'))).toBe(true);
  expect(httpCalls).toEqual(parameters.verificationUrls);
});

test('rollout failure automatically restores the verified rollback image', () => {
  let currentImage = rollbackImage;
  let rolloutCalls = 0;
  const setImages: string[] = [];
  const runner: NcdPortalKubectlRunner = (args) => {
    expect(args).not.toContain('env');
    if (args.includes('get')) return { status: 0, stdout: currentImage, stderr: '' };
    if (args.includes('set') && args.includes('image')) {
      currentImage = (args.at(-1) ?? '').split('=', 2)[1] ?? '';
      setImages.push(currentImage);
      return { status: 0, stdout: 'set', stderr: '' };
    }
    rolloutCalls += 1;
    return rolloutCalls === 1
      ? { status: 1, stdout: '', stderr: 'target rollout failed' }
      : { status: 0, stdout: 'rollback complete', stderr: '' };
  };

  const result = dispatchNcdPortalRolloutRunbook(
    'corr-rollout-failure',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    parameters,
    runner,
    successfulHttp(),
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback succeeded');
  expect(setImages).toEqual([targetImage, rollbackImage]);
});

test('unrelated healthy service automatically restores the rollback image', () => {
  const kubectl = successfulKubectl();
  const http: NcdPortalHttpRunner = () => ({
    status: 0,
    stdout: JSON.stringify({ status: 'healthy', serviceName: 'unrelated-service' }),
    stderr: '',
  });

  const result = dispatchNcdPortalRolloutRunbook(
    'corr-public-failure',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    parameters,
    kubectl.runner,
    http,
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('public verification failed');
  expect(result.stderrTail).toContain('serviceName/service containing ncd-portal');
  expect(result.stderrTail).toContain('rollback succeeded');
  const setCalls = kubectl.calls.filter((call) => call.includes('set') && call.includes('image'));
  expect(setCalls).toHaveLength(2);
  expect(setCalls[0]?.at(-1)).toBe(`ncd-portal=${targetImage}`);
  expect(setCalls.at(-1)?.at(-1)).toBe(`ncd-portal=${rollbackImage}`);
});

test('refuses an unexpected current image without mutation', () => {
  const kubectl = successfulKubectl(
    'korenetsacr.azurecr.io/korenet/ncd-portal:2222222222222222222222222222222222222222',
  );

  const result = dispatchNcdPortalRolloutRunbook(
    'corr-unexpected',
    NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    parameters,
    kubectl.runner,
    successfulHttp(),
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('refusing unexpected current image');
  expect(kubectl.calls).toHaveLength(1);
  expect(kubectl.calls[0]).toContain('get');
});

test.each(['rollout', 'health'])('failed idempotent %s check never mutates the workload', (failure) => {
  const kubectl = successfulKubectl(targetImage);
  const runner: NcdPortalKubectlRunner = (args) => {
    const result = kubectl.runner(args);
    return failure === 'rollout' && args.includes('rollout')
      ? { status: 1, stdout: '', stderr: 'rollout failed' }
      : result;
  };
  const result = dispatchNcdPortalRolloutRunbook(
    'corr-idempotent-failure', NCD_PORTAL_ROLLOUT_RUNBOOK_ID, parameters, runner,
    () => ({ status: 1, stdout: '', stderr: 'health failed' }),
  );
  expect(result.status).toBe('FAILED');
  expect(kubectl.calls.some((call) => call.includes('set'))).toBe(false);
});

test('recovery refuses an observed concurrent image change', () => {
  const concurrentImage = `korenetsacr.azurecr.io/korenet/ncd-portal:${'3'.repeat(40)}`;
  let currentImage = rollbackImage;
  const calls: string[][] = [];
  const runner: NcdPortalKubectlRunner = (args) => {
    calls.push(args);
    expect(args).not.toContain('env');
    if (args.includes('get')) return { status: 0, stdout: currentImage, stderr: '' };
    if (args.includes('set')) currentImage = targetImage;
    if (args.includes('rollout')) {
      currentImage = concurrentImage;
      return { status: 1, stdout: '', stderr: 'rollout interrupted' };
    }
    return { status: 0, stdout: '', stderr: '' };
  };
  const result = dispatchNcdPortalRolloutRunbook(
    'corr-concurrent', NCD_PORTAL_ROLLOUT_RUNBOOK_ID, parameters, runner, successfulHttp(),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback refused');
  expect(calls.filter((call) => call.includes('set'))).toHaveLength(1);
  expect(currentImage).toBe(concurrentImage);
});