import { EventEmitter } from 'node:events';
import { describe, expect, jest, test } from '@jest/globals';
import {
  CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
  dispatchPortalDeploymentRolloutRunbook,
  dispatchPortalDeploymentRolloutRunbookAsync,
  KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
  KORESETTLE_ROLLOUT_RUNBOOK_ID,
  KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID,
  type PortalDeploymentHttpRunner,
  type PortalDeploymentKubectlRunner,
  type PortalDeploymentSleepRunner,
} from './portalDeploymentRolloutRunbook';

// Worker-thread startup can exceed Jest's 5s default on loaded self-hosted
// runners; validation still happens before any command is dispatched.
jest.setTimeout(30_000);

type Case = {
  runbookId: string;
  deployment: string;
  container: string;
  repository: string;
  rollbackImage: string;
  verificationUrls: string[];
};

test('worker dispatch leaves the event loop responsive and preserves validation failures', async () => {
  let timerRan = false;
  const timer = setTimeout(() => { timerRan = true; }, 0);
  try {
    const result = await dispatchPortalDeploymentRolloutRunbookAsync('worker-test', 'UNKNOWN', {});
    expect(timerRan).toBe(true);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('runbookId is not permitted');
  } finally {
    clearTimeout(timer);
  }
});

test('worker dispatch rejects invalid CRM parameters before any command', async () => {
  const result = await dispatchPortalDeploymentRolloutRunbookAsync('worker-test', CRM_PORTAL_ROLLOUT_RUNBOOK_ID, {});
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toBe('executionIntentObject must be a separate object');
});

test('worker creation failure returns a failed result without retry', async () => {
  const result = await dispatchPortalDeploymentRolloutRunbookAsync('worker-test', CRM_PORTAL_ROLLOUT_RUNBOOK_ID, {
    unsupported: () => undefined,
  });
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollout worker could not start');
});

test('worker process failure reports an unknown mutation outcome without retry', async () => {
  const workerThreads = jest.requireActual<typeof import('node:worker_threads')>('node:worker_threads');
  const worker = new EventEmitter();
  const constructor = jest.spyOn(workerThreads, 'Worker').mockImplementation(
    () => worker as import('node:worker_threads').Worker,
  );
  try {
    const pending = dispatchPortalDeploymentRolloutRunbookAsync('worker-test', 'UNKNOWN', {});
    worker.emit('error', new Error('worker failure'));
    worker.emit('exit', 1);
    const result = await pending;
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('mutation outcome requires inspection; no automatic retry');
    expect(constructor).toHaveBeenCalledTimes(1);
  } finally {
    constructor.mockRestore();
  }
});

const KCM2_REVIEWED_SOURCE = 'ba486e7fcb551e65f6822b15a54b791f8a081724';
const KCM2_REVIEWED_IMAGE = 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:5228c6ec7c0c1b896424023c6cfcae86a4a07f80c5331a6d0a43ff5c1cf5fb76';

const cases: Case[] = [
  {
    runbookId: KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
    deployment: 'cardportal',
    container: 'cardportal',
    repository: 'korenet/kcm2-portal',
    rollbackImage: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:1dce3695698d692a8b4f41aa23b05f24981a265b44def33350b52afcb3093638',
    verificationUrls: [
      'https://kcm2.korenet.cloud/health',
      'https://kcm2.korenet.cloud/control-center',
    ],
  },
  {
    runbookId: KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID,
    deployment: 'koretradex-platform',
    container: 'koretradex-platform',
    repository: 'koretradex-platform',
    rollbackImage: 'korenetsacr.azurecr.io/koretradex-platform:1.0.0',
    verificationUrls: [
      'https://trading.korenet.cloud/healthz',
      'https://trading.korenet.cloud/readyz',
      'https://trading.korenet.cloud/control-center',
    ],
  },
];

function parameters(
  item: Case,
  commit = item.runbookId === KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID
    ? KCM2_REVIEWED_SOURCE
    : '1'.repeat(40),
): Record<string, unknown> {
  return {
    namespace: 'default',
    deployment: item.deployment,
    container: item.container,
    image: item.runbookId === KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID
      ? KCM2_REVIEWED_IMAGE
      : `korenetsacr.azurecr.io/${item.repository}:${commit}`,
    sourceCommit: commit,
    rollbackImage: item.rollbackImage,
    rollbackOnFailure: true,
    verificationUrls: item.verificationUrls,
    executionIntentObject: {
      reason: `Roll out the approved ${item.deployment} image`,
      requestedBy: 'release-operator',
      target: `deployment/default/${item.deployment}`,
    },
  };
}

function successfulHttp(item: Case, calls: string[] = []): PortalDeploymentHttpRunner {
  return (url) => {
    calls.push(url);
    if (url === 'https://kcm2.korenet.cloud/health') {
      return {
        status: 0,
        stdout: JSON.stringify({ status: 'healthy', module: 'CardManagementPortal' }),
        stderr: '',
      };
    }
    if (url === 'https://kcm2.korenet.cloud/control-center') {
      return { status: 0, stdout: '<title>KCM2 | Control Center</title>', stderr: '' };
    }
    if (url === 'https://trading.korenet.cloud/healthz') {
      return {
        status: 0,
        stdout: JSON.stringify({ status: 'ok', service: 'koretradex-platform' }),
        stderr: '',
      };
    }
    if (url === 'https://trading.korenet.cloud/readyz') {
      return {
        status: 0,
        stdout: JSON.stringify({ status: 'ready', executionMode: 'propose-only' }),
        stderr: '',
      };
    }
    return { status: 0, stdout: '<h1>KoreTradeX Control Center</h1>', stderr: '' };
  };
}

function successfulKubectl(
  item: Case,
  initialImage = item.rollbackImage,
  runtimeImage = initialImage,
): {
  runner: PortalDeploymentKubectlRunner;
  calls: string[][];
  setImages: string[];
} {
  let currentImage = initialImage;
  const calls: string[][] = [];
  const setImages: string[] = [];
  const runner: PortalDeploymentKubectlRunner = (args) => {
    calls.push(args);
    if (args.includes('pods')) {
      return {
        status: 0,
        stdout: JSON.stringify({
          items: [{
            status: {
              conditions: [{ type: 'Ready', status: 'True' }],
              containerStatuses: [{
                name: item.container,
                ready: true,
                imageID: `docker-pullable://${runtimeImage}`,
              }],
            },
          }],
        }),
        stderr: '',
      };
    }
    if (args.includes('get')) return { status: 0, stdout: currentImage, stderr: '' };
    if (args.includes('set') && args.includes('image')) {
      currentImage = (args.at(-1) ?? '').split('=', 2)[1] ?? '';
      setImages.push(currentImage);
      return { status: 0, stdout: `image set to ${currentImage}`, stderr: '' };
    }
    return { status: 0, stdout: 'rollout complete', stderr: '' };
  };
  return { runner, calls, setImages };
}

describe.each(cases)('$deployment rollout', (item) => {
  test('applies, verifies, and anti-reversion checks the exact deployment image', () => {
    const kubectl = successfulKubectl(item);
    const request = parameters(item);

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-success',
      item.runbookId,
      request,
      kubectl.runner,
      successfulHttp(item),
    );

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('APPLIED');
    expect(kubectl.calls).toContainEqual([
      '-n', 'default', 'set', 'image', `deployment/${item.deployment}`,
      `${item.container}=${request['image']}`,
    ]);
    expect(kubectl.calls.filter((call) => call.includes('get'))).toHaveLength(3);
  });

  test('dry run reads only the current image', () => {
    const kubectl = successfulKubectl(item);
    let httpCalls = 0;

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-dry',
      item.runbookId,
      { ...parameters(item), dryRun: true },
      kubectl.runner,
      () => {
        httpCalls += 1;
        return { status: 0, stdout: '', stderr: '' };
      },
    );

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('DRY_RUN');
    expect(kubectl.calls).toHaveLength(1);
    expect(httpCalls).toBe(0);
  });

  test.each([
    ['namespace', { namespace: 'other' }],
    ['deployment', { deployment: 'other' }],
    ['container', { container: 'other' }],
    ['image', { image: `korenetsacr.azurecr.io/${item.repository}:invalid` }],
    ['sourceCommit', { sourceCommit: 'not-a-commit' }],
    ['rollbackImage', { rollbackImage: 'other' }],
    ['rollbackOnFailure', { rollbackOnFailure: false }],
    ['verificationUrls', { verificationUrls: [...item.verificationUrls].reverse() }],
    ['executionIntentObject', { executionIntentObject: null }],
  ])('rejects invalid %s before Kubernetes', (field, override) => {
    let calls = 0;
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-invalid',
      item.runbookId,
      { ...parameters(item), ...override },
      () => {
        calls += 1;
        return { status: 0, stdout: item.rollbackImage, stderr: '' };
      },
      successfulHttp(item),
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain(String(field));
    expect(calls).toBe(0);
  });

  test('rollout failure restores the exact rollback image', () => {
    let currentImage = item.rollbackImage;
    let rolloutCalls = 0;
    const setImages: string[] = [];
    const runner: PortalDeploymentKubectlRunner = (args) => {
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

    const request = parameters(item);
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-rollback', item.runbookId, request, runner, successfulHttp(item),
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('rollback succeeded');
    expect(setImages).toEqual([request['image'], item.rollbackImage]);
  });

  test('public marker failure restores the rollback image', () => {
    const kubectl = successfulKubectl(item);
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-public',
      item.runbookId,
      parameters(item),
      kubectl.runner,
      (url) => {
        const valid = successfulHttp(item)(url);
        return url.endsWith('/control-center')
          ? { status: 0, stdout: '<html>old portal</html>', stderr: '' }
          : valid;
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain(
      item.runbookId === KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID
        ? 'KCM2 | Control Center marker'
        : 'KoreTradeX Control Center marker',
    );
    expect(kubectl.setImages.at(-1)).toBe(item.rollbackImage);
  });

  test('retries a stale KCM2 public shell before accepting the current marker', () => {
    if (item.runbookId !== KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID) return;
    const kubectl = successfulKubectl(item);
    let controlCenterCalls = 0;
    const sleepCalls: number[] = [];
    const sleep: PortalDeploymentSleepRunner = (milliseconds) => {
      sleepCalls.push(milliseconds);
    };

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ingress-propagation',
      item.runbookId,
      parameters(item),
      kubectl.runner,
      (url) => {
        if (url.endsWith('/health')) {
          return {
            status: 0,
            stdout: JSON.stringify({ status: 'healthy', module: 'CardManagementPortal' }),
            stderr: '',
          };
        }
        controlCenterCalls += 1;
        return {
          status: 0,
          stdout: controlCenterCalls === 1
            ? '<html>legacy card portal shell</html>'
            : '<title>KCM2 | Control Center</title>',
          stderr: '',
        };
      },
      sleep,
    );

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('verified on attempt 2');
    expect(controlCenterCalls).toBe(2);
    expect(sleepCalls).toEqual([5_000]);
    expect(kubectl.setImages).toEqual([parameters(item)['image']]);
  });

  test('retries a transient KCM2 health transport failure before accepting the current surface', () => {
    if (item.runbookId !== KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID) return;
    const kubectl = successfulKubectl(item);
    const fallback = successfulHttp(item);
    let healthCalls = 0;
    const sleepCalls: number[] = [];

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ingress-transport-recovery',
      item.runbookId,
      parameters(item),
      kubectl.runner,
      (url) => {
        if (url.endsWith('/health')) {
          healthCalls += 1;
          if (healthCalls === 1) {
            return { status: 1, stdout: '', stderr: 'connection refused' };
          }
        }
        return fallback(url);
      },
      (milliseconds) => sleepCalls.push(milliseconds),
    );

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('verified on attempt 2');
    expect(healthCalls).toBe(2);
    expect(sleepCalls).toEqual([5_000]);
    expect(kubectl.setImages).toEqual([parameters(item)['image']]);
  });

  test('rolls KCM2 back after bounded transport retries are exhausted', () => {
    if (item.runbookId !== KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID) return;
    const kubectl = successfulKubectl(item);
    let healthCalls = 0;
    const sleepCalls: number[] = [];

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ingress-transport-exhausted',
      item.runbookId,
      parameters(item),
      kubectl.runner,
      (url) => {
        if (url.endsWith('/health')) healthCalls += 1;
        return { status: 1, stdout: '', stderr: 'connection refused' };
      },
      (milliseconds) => sleepCalls.push(milliseconds),
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('connection refused after 5 attempts');
    expect(result.stderrTail).toContain('rollback succeeded');
    expect(healthCalls).toBe(5);
    expect(sleepCalls).toEqual([5_000, 5_000, 5_000, 5_000]);
    expect(kubectl.setImages.at(-1)).toBe(item.rollbackImage);
  });

  test('refuses an unexpected current image without mutation', () => {
    const kubectl = successfulKubectl(
      item,
      `korenetsacr.azurecr.io/${item.repository}:${'2'.repeat(40)}`,
    );
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-unexpected', item.runbookId, parameters(item), kubectl.runner, successfulHttp(item),
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('refusing unexpected current image');
    expect(kubectl.calls).toHaveLength(1);
  });
});

test('KCM2 accepts the attested legacy portal tag and never treats the sidecar as rollback', () => {
  const item = cases[0];
  const kubectl = successfulKubectl(
    item,
    'korenetsacr.azurecr.io/korenet/cardportal:m365-20260727',
  );

  const result = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-current',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    kubectl.runner,
    successfulHttp(item),
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(item.rollbackImage).toContain('/korenet/kcm2-portal@sha256:');
  expect(item.rollbackImage).not.toContain('african-ai-engine');
});

test('KCM2 accepts the attested 7.7.8-treasury tag when the Ready pod attests its digest', () => {
  const item = cases[0];
  const tag = 'korenetsacr.azurecr.io/korenet/cardportal:7.7.8-treasury';
  const digest =
    'korenetsacr.azurecr.io/korenet/cardportal@sha256:99af1a75ac9fd51aa2e91d3a3f06d728cf89554f137d9fb1adf64d8e2da537ca';

  const accepted = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-treasury-attested',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    successfulKubectl(item, tag, digest).runner,
    successfulHttp(item),
  );
  expect(accepted.status).toBe('COMPLETED');

  const unattested = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-treasury-unattested',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    successfulKubectl(item, tag, item.rollbackImage).runner,
    successfulHttp(item),
  );
  expect(unattested.status).toBe('FAILED');
  expect(unattested.stderrTail).toContain('does not attest');

  const digestRollback = /^(?:korenetsacr\.azurecr\.io\/korenet\/kcm2-portal@sha256:[a-f0-9]{64}|korenetsacr\.azurecr\.io\/korenet\/cardportal@sha256:(?:1ac33f7f09eb75f358b2b21ef834973b6f1efc798da1897f5b1fd514f64cd01c|edae53c0c5204e16e16f1a6ea9e25492de6db911bfbe278b24183f1070075df1|99af1a75ac9fd51aa2e91d3a3f06d728cf89554f137d9fb1adf64d8e2da537ca))$/;
  expect(digestRollback.test(digest)).toBe(true);

  const rollbackAccepted = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-treasury-rollback',
    item.runbookId,
    { ...parameters(item), rollbackImage: digest, dryRun: true },
    successfulKubectl(item, digest).runner,
    successfulHttp(item),
  );
  expect(rollbackAccepted.status).toBe('COMPLETED');
});

test('KCM2 accepts only the attested African AI migration digest', () => {
  const item = cases[0];
  const attestedDigest =
    'korenetsacr.azurecr.io/korenet/african-ai-engine@sha256:8b88fc8ea847647cc97ce841db22ddc5f5b9066f7f5564d5839736699655ede9';

  const accepted = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-african-source',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    successfulKubectl(item, attestedDigest).runner,
    successfulHttp(item),
  );
  const mutableTag = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-african-tag',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    successfulKubectl(item, 'korenetsacr.azurecr.io/korenet/african-ai-engine:2.0.3').runner,
    successfulHttp(item),
  );
  const otherDigest = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-african-other',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    successfulKubectl(
      item,
      'korenetsacr.azurecr.io/korenet/african-ai-engine@sha256:8b88fc8ea847647cc97ce841db22ddc5f5b9066f7f5564d5839736699655ede8',
    ).runner,
    successfulHttp(item),
  );

  expect(accepted.status).toBe('COMPLETED');
  expect(accepted.stdoutTail).toContain('DRY_RUN');
  expect(mutableTag.status).toBe('FAILED');
  expect(mutableTag.stderrTail).toContain('Ready pod does not attest');
  expect(otherDigest.status).toBe('FAILED');
  expect(otherDigest.stderrTail).toContain('refusing unexpected current image');
});

test('KCM2 accepts the African AI tag only when a Ready pod attests the approved digest', () => {
  const item = cases[0];
  const mutableTag = 'korenetsacr.azurecr.io/korenet/african-ai-engine:2.0.3';
  const attestedDigest =
    'korenetsacr.azurecr.io/korenet/african-ai-engine@sha256:8b88fc8ea847647cc97ce841db22ddc5f5b9066f7f5564d5839736699655ede9';
  const wrongDigest =
    'korenetsacr.azurecr.io/korenet/african-ai-engine@sha256:8b88fc8ea847647cc97ce841db22ddc5f5b9066f7f5564d5839736699655ede8';

  const acceptedKubectl = successfulKubectl(item, mutableTag, attestedDigest);
  const accepted = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-african-tag-attested',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    acceptedKubectl.runner,
    successfulHttp(item),
  );
  const rejectedKubectl = successfulKubectl(item, mutableTag, wrongDigest);
  const rejected = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-african-tag-wrong-digest',
    item.runbookId,
    { ...parameters(item), dryRun: true },
    rejectedKubectl.runner,
    successfulHttp(item),
  );

  expect(accepted.status).toBe('COMPLETED');
  expect(accepted.stdoutTail).toContain('DRY_RUN');
  expect(acceptedKubectl.calls.filter((call) => call.includes('pods'))).toHaveLength(1);
  expect(rejected.status).toBe('FAILED');
  expect(rejected.stderrTail).toContain('Ready pod does not attest');
  expect(rejectedKubectl.calls.filter((call) => call.includes('set'))).toHaveLength(0);
});

test('KCM2 accepts the current dedicated digest as rollback and restores it on failure', () => {
  const item = cases[0];
  const liveDigest = `korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:${'c'.repeat(64)}`;
  let currentImage = liveDigest;
  let rolloutCalls = 0;
  const setImages: string[] = [];
  const runner: PortalDeploymentKubectlRunner = (args) => {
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

  const result = dispatchPortalDeploymentRolloutRunbook(
    'corr-kcm2-repeat-rollout',
    item.runbookId,
    { ...parameters(item), rollbackImage: liveDigest },
    runner,
    successfulHttp(item),
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback succeeded');
  expect(setImages).toEqual([parameters(item)['image'], liveDigest]);
});

test('KCM2 accepts only reviewed source commit and digest pairs', () => {
  const item = cases[0];
  const reviewedImage = 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:e55408f4fdd83e918115849ed6e12e9a532cd7206b2fb64eaeaf03f48e339b6c';
  const reviewedSource = '5e457ddab594ea6f88db72c041e56fe965111848';
  const current = 'korenetsacr.azurecr.io/korenet/cardportal:m365-20260727';

  const accepted = dispatchPortalDeploymentRolloutRunbook(
    'corr-reviewed-kcm2',
    item.runbookId,
    { ...parameters(item), image: reviewedImage, sourceCommit: reviewedSource, execute: false },
    successfulKubectl(item, current).runner,
    successfulHttp(item),
  );
  expect(accepted.status).toBe('COMPLETED');

  const rejected = dispatchPortalDeploymentRolloutRunbook(
    'corr-mismatched-kcm2',
    item.runbookId,
    {
      ...parameters(item),
      image: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:4100735f2d4d5cf572b5069bafab56ca7a2840f15a5d128cdecd0d78d138382c',
      sourceCommit: reviewedSource,
      execute: false,
    },
    successfulKubectl(item, current).runner,
    successfulHttp(item),
  );
  expect(rejected.status).toBe('FAILED');
  expect(rejected.stderrTail).toContain('reviewed digest for sourceCommit');
});

test('rejects unknown runbooks before Kubernetes', () => {
  let calls = 0;
  const result = dispatchPortalDeploymentRolloutRunbook(
    'corr-unknown',
    'RB-UNKNOWN',
    {},
    () => {
      calls += 1;
      return { status: 0, stdout: '', stderr: '' };
    },
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toBe('runbookId is not permitted');
  expect(calls).toBe(0);
});

describe('CRM Portal rollout', () => {
  const sourceCommit = '9'.repeat(40);
  const targetImage = `korenetsacr.azurecr.io/crm-portal@sha256:${'a'.repeat(64)}`;
  const rollbackImage =
    'korenetsacr.azurecr.io/crm-portal@sha256:2b67cea6e9fd22910e7fb5f5b4f08c432ce64c9d630164bc295c91aeefae8311';
  const item: Case = {
    runbookId: CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
    deployment: 'crm-portal',
    container: 'crm-portal',
    repository: 'crm-portal',
    rollbackImage,
    verificationUrls: ['https://crm.korenet.cloud/health'],
  };
  const request = (): Record<string, unknown> => ({
    namespace: 'default',
    deployment: 'crm-portal',
    container: 'crm-portal',
    image: targetImage,
    sourceCommit,
    rollbackImage,
    rollbackOnFailure: true,
    verificationUrls: item.verificationUrls,
    executionIntentObject: {
      reason: 'Deploy the reviewed CRM Crypto workflow',
      requestedBy: 'release-operator',
      target: 'deployment/default/crm-portal',
    },
  });
  const healthy: PortalDeploymentHttpRunner = () => ({
    status: 0,
    stdout: JSON.stringify({ status: 'healthy', serviceName: 'crm-portal--crm-korenet-cloud' }),
    stderr: '',
  });

  test('applies and verifies an immutable digest with separate source evidence', () => {
    const kubectl = successfulKubectl(item);
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-success',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      request(),
      kubectl.runner,
      healthy,
    );

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('APPLIED');
    expect(kubectl.setImages).toEqual([targetImage]);
    expect(kubectl.calls.filter((call) => call.includes('get'))).toHaveLength(3);
    expect(kubectl.calls.some((call) => call.includes('env'))).toBe(false);
  });

  test('accepts the attested current CRM tag and applies the reviewed digest', () => {
    const currentTag =
      'korenetsacr.azurecr.io/crm-portal:3731d1111f9a15f3fc82ad1166510fa2ae0c50cb';
    const currentDigest =
      'korenetsacr.azurecr.io/crm-portal@sha256:f2cdcd8f2960c994b24eb49a2b427216545bb54a43efb8a83ea0ce14182294ce';
    const kubectl = successfulKubectl(item, currentTag, currentDigest);

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-tag-attested',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      request(),
      kubectl.runner,
      healthy,
    );

    expect(result.status).toBe('COMPLETED');
    expect(kubectl.setImages).toEqual([targetImage]);
    expect(kubectl.calls.filter((call) => call.includes('pods'))).toHaveLength(1);
  });

  test('preserves existing access when image mutation fails', () => {
    const calls: string[][] = [];
    const runner: PortalDeploymentKubectlRunner = (args) => {
      calls.push(args);
      if (args.includes('get')) return { status: 0, stdout: rollbackImage, stderr: '' };
      if (args.includes('set') && args.includes('image')) {
        return { status: 1, stdout: '', stderr: 'image mutation refused' };
      }
      return { status: 0, stdout: 'env set', stderr: '' };
    };

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-image-refused',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      request(),
      runner,
      healthy,
    );

    expect(result.status).toBe('FAILED');
    expect(calls.some((call) => call.includes('env'))).toBe(false);
  });

  test.each([
    ['mutable image tag', { image: `korenetsacr.azurecr.io/crm-portal:${sourceCommit}` }],
    ['malformed source commit', { sourceCommit: 'not-a-commit' }],
    ['wrong rollback digest', { rollbackImage: targetImage }],
  ])('rejects %s before Kubernetes', (_label, override) => {
    let calls = 0;
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-invalid',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      { ...request(), ...override },
      () => {
        calls += 1;
        return { status: 0, stdout: rollbackImage, stderr: '' };
      },
      healthy,
    );

    expect(result.status).toBe('FAILED');
    expect(calls).toBe(0);
  });

  test('retries a retiring ingress backend before accepting CRM health', () => {
    const kubectl = successfulKubectl(item);
    const delays: number[] = [];
    let attempts = 0;
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-ingress-convergence',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      request(),
      kubectl.runner,
      (url) => {
        attempts += 1;
        return attempts === 1
          ? { status: 1, stdout: '', stderr: 'read timed out' }
          : healthy(url);
      },
      (milliseconds) => { delays.push(milliseconds); },
    );

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('verified on attempt 2');
    expect(attempts).toBe(2);
    expect(delays).toEqual([5_000]);
    expect(kubectl.setImages).toEqual([targetImage]);
    expect(kubectl.calls.filter((call) => call.includes('get'))).toHaveLength(3);
    expect(kubectl.calls.some((call) => call.includes('env'))).toBe(false);
  });

  test('rolls back after bounded CRM transport retries are exhausted', () => {
    const kubectl = successfulKubectl(item);
    const delays: number[] = [];
    let attempts = 0;
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-ingress-timeout',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      request(),
      kubectl.runner,
      () => {
        attempts += 1;
        return { status: 1, stdout: '', stderr: 'read timed out' };
      },
      (milliseconds) => { delays.push(milliseconds); },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('after 25 attempts');
    expect(result.stderrTail).toContain('rollback succeeded');
    expect(attempts).toBe(25);
    expect(delays).toEqual(Array<number>(24).fill(5_000));
    expect(kubectl.setImages).toEqual([targetImage, rollbackImage]);
    expect(kubectl.calls.some((call) => call.includes('env'))).toBe(false);
  });

  // Connection-refused fails instantly, so attempts x delay is the only real budget.
  test('CRM retry budget outlasts the persistent-affinity stale-endpoint window', () => {
    const kubectl = successfulKubectl(item);
    const delays: number[] = [];
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-budget',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      request(),
      kubectl.runner,
      () => ({ status: 1, stdout: '', stderr: 'connect() failed (111: Connection refused)' }),
      (milliseconds) => { delays.push(milliseconds); },
    );

    expect(result.status).toBe('FAILED');
    const budgetMs = delays.reduce((total, value) => total + value, 0);
    expect(budgetMs).toBeGreaterThanOrEqual(120_000);
  });

  test('restores the exact live digest when health verification fails', () => {
    const kubectl = successfulKubectl(item);
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-health-fail',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      request(),
      kubectl.runner,
      () => ({ status: 0, stdout: JSON.stringify({ status: 'degraded' }), stderr: '' }),
      () => undefined,
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('rollback succeeded');
    expect(kubectl.setImages).toEqual([targetImage, rollbackImage]);
    expect(kubectl.calls.some((call) => call.includes('env'))).toBe(false);
  });

  test('accepts the current live digest as rollback and restores exactly that digest', () => {
    const liveDigest = `korenetsacr.azurecr.io/crm-portal@sha256:${'c'.repeat(64)}`;
    let currentImage = liveDigest;
    let rolloutCalls = 0;
    const setImages: string[] = [];
    const runner: PortalDeploymentKubectlRunner = (args) => {
      if (args.includes('get')) return { status: 0, stdout: currentImage, stderr: '' };
      if (args.includes('set') && args.includes('image')) {
        currentImage = (args.at(-1) ?? '').split('=', 2)[1] ?? '';
        setImages.push(currentImage);
        return { status: 0, stdout: 'set', stderr: '' };
      }
      if (args.includes('set') && args.includes('env')) {
        return { status: 0, stdout: 'env set', stderr: '' };
      }
      rolloutCalls += 1;
      return rolloutCalls === 1
        ? { status: 1, stdout: '', stderr: 'target rollout failed' }
        : { status: 0, stdout: 'rollback complete', stderr: '' };
    };

    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-crm-live-rollback',
      CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
      { ...request(), rollbackImage: liveDigest },
      runner,
      healthy,
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('rollback succeeded');
    expect(setImages).toEqual([targetImage, liveDigest]);
  });
});

describe('koresettle omega-777-v1.4 rollout', () => {
  const RELEASE_COMMIT = '55c3fb58363aa5fc61ec08efd738d0615ac559d6';
  const TARGET_IMAGE =
    'korenetsacr.azurecr.io/koresettle@sha256:1724b27785038c5bedd5b4c02d3873ce63d55edf2131dd772318aabbd159c374';
  const LIVE_IMAGE =
    'korenetsacr.azurecr.io/koresettle:77.7.7@sha256:546c9db71e8e2abebd91cabc204a19c899ed79b68947b92761796c69d033e9e0';
  const URLS = [
    'http://koresettle.default.svc.cluster.local/healthz',
    'http://koresettle.default.svc.cluster.local/readyz',
  ];

  function koresettleParameters(overrides: Record<string, unknown> = {}): Record<string, unknown> {
    return {
      namespace: 'default',
      deployment: 'koresettle',
      container: 'koresettle',
      image: TARGET_IMAGE,
      sourceCommit: RELEASE_COMMIT,
      rollbackImage: LIVE_IMAGE,
      rollbackOnFailure: true,
      verificationUrls: URLS,
      executionIntentObject: {
        reason: 'Deploy the omega-777-v1.4 security-remediated koresettle image',
        requestedBy: 'release-operator',
        target: 'deployment/default/koresettle',
      },
      ...overrides,
    };
  }

  const healthyKoresettle: PortalDeploymentHttpRunner = (url) => {
    if (url.endsWith('/healthz')) {
      return { status: 0, stdout: JSON.stringify({ status: 'LIVE', service: 'koresettle' }), stderr: '' };
    }
    return { status: 0, stdout: JSON.stringify({ status: 'READY', service: 'koresettle' }), stderr: '' };
  };

  function koresettleKubectl(initialImage = LIVE_IMAGE) {
    let currentImage = initialImage;
    const setImages: string[] = [];
    const calls: string[][] = [];
    const runner: PortalDeploymentKubectlRunner = (args) => {
      calls.push(args);
      if (args.includes('get')) return { status: 0, stdout: currentImage, stderr: '' };
      if (args.includes('set') && args.includes('image')) {
        currentImage = (args.at(-1) ?? '').split('=', 2)[1] ?? '';
        setImages.push(currentImage);
        return { status: 0, stdout: `image set to ${currentImage}`, stderr: '' };
      }
      return { status: 0, stdout: 'rollout complete', stderr: '' };
    };
    return { runner, setImages, calls };
  }

  test('rejects a tag-format target image', () => {
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-tag', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters({ image: 'korenetsacr.azurecr.io/koresettle:omega-777-v1.4' }),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('image must match');
  });

  test('rejects a digest not approved for the source commit', () => {
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-unapproved', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters({
        image: `korenetsacr.azurecr.io/koresettle@sha256:${'9'.repeat(64)}`,
      }),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('reviewed digest for sourceCommit');
  });

  test('rejects the superseded unsafe draft digest even with the release commit', () => {
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-unsafe', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters({
        image: 'korenetsacr.azurecr.io/koresettle@sha256:67ff6f8ed39f9475984b3c89f2a9bd4ea59605dd12f8c8a8a2bc47b599c51baf',
      }),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('reviewed digest for sourceCommit');
  });

  test('rejects unexpected verification urls', () => {
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-urls', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters({ verificationUrls: [...URLS].reverse() }),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('verificationUrls must be');
  });

  test('applies the approved digest and verifies in-cluster health', () => {
    const kubectl = koresettleKubectl();
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-apply', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters(), kubectl.runner, healthyKoresettle, () => undefined,
    );
    expect(result.status).toBe('COMPLETED');
    expect(kubectl.setImages).toEqual([TARGET_IMAGE]);
    expect(kubectl.calls.some((call) => call.includes('env'))).toBe(false);
  });

  test('is idempotent when the target digest is already live', () => {
    const kubectl = koresettleKubectl(TARGET_IMAGE);
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-idem', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters(), kubectl.runner, healthyKoresettle, () => undefined,
    );
    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('IDEMPOTENT');
    expect(kubectl.setImages).toEqual([]);
  });

  test('restores the exact live digest when health verification fails', () => {
    const kubectl = koresettleKubectl();
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-health-fail', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters(), kubectl.runner,
      () => ({ status: 0, stdout: JSON.stringify({ status: 'degraded' }), stderr: '' }),
      () => undefined,
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('rollback succeeded');
    expect(kubectl.setImages).toEqual([TARGET_IMAGE, LIVE_IMAGE]);
  });

  test('refuses to mutate when the live image is neither rollback nor target', () => {
    const kubectl = koresettleKubectl('korenetsacr.azurecr.io/koresettle:unexpected');
    const result = dispatchPortalDeploymentRolloutRunbook(
      'corr-ks-drift', KORESETTLE_ROLLOUT_RUNBOOK_ID,
      koresettleParameters(), kubectl.runner, healthyKoresettle, () => undefined,
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('refusing unexpected current image');
    expect(kubectl.setImages).toEqual([]);
  });
});
