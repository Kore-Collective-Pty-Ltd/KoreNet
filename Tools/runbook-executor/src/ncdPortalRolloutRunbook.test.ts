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

test('digest rollback requires observed pod evidence even with the signed source tag', () => {
  const sourceImage = 'korenetsacr.azurecr.io/korenet/ncd-portal:legacy-release';
  const kubectl = successfulKubectl(sourceImage);
  const result = dispatchNcdPortalRolloutRunbook(
    'corr-digest-no-evidence', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...parameters, rollbackImage: `korenetsacr.azurecr.io/korenet/ncd-portal@sha256:${'a'.repeat(64)}`,
      rollbackSourceImage: sourceImage, dryRun: true },
    kubectl.runner, successfulHttp(),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback baseline');
  expect(kubectl.calls.every(call => call.includes('get'))).toBe(true);
  expect(kubectl.calls.length).toBeGreaterThan(1);
});

const legacyImage = 'korenetsacr.azurecr.io/korenet/ncd-portal:legacy-release';
const bridgeDigestImage = `korenetsacr.azurecr.io/korenet/ncd-portal@sha256:${'a'.repeat(64)}`;
const digestParameters = { ...parameters, rollbackImage: bridgeDigestImage, rollbackSourceImage: legacyImage };

function digestKubectl(options: {
  initialImage?: string;
  baseline?: (fields: string[], read: number) => string[];
  pods?: (rows: string[][], image: string) => string[][];
  failRollout?: boolean;
  podReadFailure?: boolean;
  concurrentRecovery?: boolean;
} = {}): { runner: NcdPortalKubectlRunner; calls: string[][]; mutations: string[] } {
  let image = options.initialImage ?? legacyImage;
  let baselineReads = 0;
  const calls: string[][] = [];
  const mutations: string[] = [];
  const runner: NcdPortalKubectlRunner = (args) => {
    calls.push(args);
    expect(args).not.toContain('env');
    if (args.includes('get') && args.includes('pods')) {
      if (options.podReadFailure) return { status: 1, stdout: '', stderr: 'unavailable' };
      let rows = ['ncd-portal-0', 'ncd-portal-1'].map(name => [
        name, 'test-sts-uid', '', 'revision-1', image, `docker-pullable://${bridgeDigestImage}`, 'true',
      ]);
      rows = options.pods?.(rows, image) ?? rows;
      return { status: 0, stdout: rows.map(row => row.join('\t')).join('\n') + '\n', stderr: '' };
    }
    if (args.includes('get') && args.at(-1)?.includes('.metadata.uid')) {
      let fields = ['test-sts-uid', '206', '206', '2', '2', '2', 'revision-1', 'revision-1', image];
      fields = options.baseline?.(fields, ++baselineReads) ?? fields;
      return { status: 0, stdout: fields.join('\t'), stderr: '' };
    }
    if (args.includes('get')) return { status: 0, stdout: image, stderr: '' };
    if (args.includes('set')) {
      image = args.at(-1)!.split('=')[1];
      mutations.push(image);
      return { status: 0, stdout: 'set', stderr: '' };
    }
    if (args.includes('rollout') && image === targetImage && options.failRollout) {
      if (options.concurrentRecovery) image = `${legacyImage}-other`;
      return { status: 1, stdout: '', stderr: 'target rollout failed' };
    }
    return { status: 0, stdout: 'ready', stderr: '' };
  };
  return { runner, calls, mutations };
}

test.each(['', 'docker-pullable://', 'containerd://'])('digest dry run verifies baseline and pod evidence with prefix %s', prefix => {
  const kubectl = digestKubectl({ pods: rows => rows.map(row => {
    row[5] = `${prefix}${bridgeDigestImage}`;
    return row;
  }) });
  const http = jest.fn(successfulHttp());
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-dry', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...digestParameters, dryRun: true }, kubectl.runner, http);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(kubectl.calls).toHaveLength(4);
  expect(kubectl.calls.every(call => call.includes('get'))).toBe(true);
  expect(http).not.toHaveBeenCalled();
});

test('digest baseline permits retry after an already-restored immutable image', () => {
  const kubectl = digestKubectl({ initialImage: bridgeDigestImage });
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-retry', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...digestParameters, dryRun: true }, kubectl.runner, successfulHttp());
  expect(result.status).toBe('COMPLETED');
  expect(kubectl.mutations).toEqual([]);
  expect(kubectl.calls).toHaveLength(4);
});

test('digest parameters do not mutate an already-applied target', () => {
  const kubectl = digestKubectl({ initialImage: targetImage });
  const http = jest.fn(successfulHttp());
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-idempotent', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, http);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('IDEMPOTENT');
  expect(kubectl.mutations).toEqual([]);
  expect(http).toHaveBeenCalledTimes(2);
});

test.each(['generation', 'replicas', 'revision', 'source', 'concurrent'])('rejects unstable digest baseline: %s', failure => {
  const kubectl = digestKubectl({ baseline: (fields, read) => {
    if (failure === 'generation') fields[2] = '205';
    if (failure === 'replicas') fields[4] = '1';
    if (failure === 'revision') fields[7] = 'revision-2';
    if (failure === 'source') fields[8] = `${legacyImage}-other`;
    if (failure === 'concurrent' && read === 2) fields[0] = 'recreated-uid';
    return fields;
  } });
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-baseline', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, successfulHttp());
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback baseline');
  expect(kubectl.mutations).toEqual([]);
});

test.each(['digest', 'owner', 'missing', 'duplicate', 'deleting', 'revision', 'source', 'ready', 'malformed'])('rejects invalid rollback pod evidence: %s', failure => {
  const kubectl = digestKubectl({ pods: rows => {
    if (failure === 'digest') rows[0][5] = bridgeDigestImage.replace('a'.repeat(64), 'b'.repeat(64));
    if (failure === 'owner') rows[0][1] = 'other-sts';
    if (failure === 'missing') rows.pop();
    if (failure === 'duplicate') rows[1][0] = rows[0][0];
    if (failure === 'deleting') rows[0][2] = '2026-09-17T00:00:00Z';
    if (failure === 'revision') rows[0][3] = 'old-revision';
    if (failure === 'source') rows[0][4] = `${legacyImage}-other`;
    if (failure === 'ready') rows[0][6] = 'false';
    if (failure === 'malformed') rows[0].pop();
    return rows;
  } });
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-pods', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, successfulHttp());
  expect(result.status).toBe('FAILED');
  expect(kubectl.mutations).toEqual([]);
});

test('unavailable pod evidence refuses digest rollout', () => {
  const kubectl = digestKubectl({ podReadFailure: true });
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-unavailable', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, successfulHttp());
  expect(result.status).toBe('FAILED');
  expect(kubectl.mutations).toEqual([]);
});

test('verified digest baseline allows the unchanged target rollout', () => {
  const kubectl = digestKubectl();
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-apply', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, successfulHttp());
  expect(result.status).toBe('COMPLETED');
  expect(kubectl.mutations).toEqual([targetImage]);
});

test('failed target restores and verifies the digest, never the legacy tag', () => {
  const kubectl = digestKubectl({ failRollout: true });
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-restore', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, successfulHttp());
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback succeeded');
  expect(kubectl.mutations).toEqual([targetImage, bridgeDigestImage]);
});

test('recovery does not claim success when restored pods have the wrong digest', () => {
  const kubectl = digestKubectl({ failRollout: true, pods: (rows, image) => {
    if (image === bridgeDigestImage) rows[0][5] = 'unknown';
    return rows;
  } });
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-bad-restore', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, successfulHttp());
  expect(result.stderrTail).toContain('rollback digest verification failed');
  expect(result.stderrTail).not.toContain('rollback succeeded');
});

test('digest recovery still refuses a concurrent image change', () => {
  const kubectl = digestKubectl({ failRollout: true, concurrentRecovery: true });
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-concurrent', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    digestParameters, kubectl.runner, successfulHttp());
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback refused');
  expect(kubectl.mutations).toEqual([targetImage]);
});

test.each([
  { rollbackSourceImage: targetImage },
  { rollbackSourceImage: 'other.azurecr.io/korenet/ncd-portal:legacy' },
  { rollbackImage: `${bridgeDigestImage.slice(0, -1)}Z` },
  { rollbackImage: bridgeDigestImage.replace('/ncd-portal@', '/other@') },
  { image: bridgeDigestImage },
])('rejects invalid digest binding before Kubernetes reads: %j', override => {
  const kubectl = digestKubectl();
  const result = dispatchNcdPortalRolloutRunbook('corr-digest-invalid', NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    { ...digestParameters, ...override }, kubectl.runner, successfulHttp());
  expect(result.status).toBe('FAILED');
  expect(kubectl.calls).toEqual([]);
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