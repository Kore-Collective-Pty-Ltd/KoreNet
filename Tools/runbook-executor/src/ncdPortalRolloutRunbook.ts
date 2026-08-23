import { spawnSync } from 'node:child_process';

export const NCD_PORTAL_ROLLOUT_RUNBOOK_ID = 'RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001';

export type NcdPortalRolloutResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

export type NcdPortalCommandResult = {
  status: number | null;
  stdout: string;
  stderr: string;
};

export type NcdPortalKubectlRunner = (args: string[]) => NcdPortalCommandResult;
export type NcdPortalHttpRunner = (url: string) => NcdPortalCommandResult;

const ALLOWED_NAMESPACE = 'default';
const ALLOWED_STATEFUL_SET = 'ncd-portal';
const ALLOWED_CONTAINER = 'ncd-portal';
const IMAGE_PREFIX = 'korenetsacr.azurecr.io/korenet/ncd-portal:';
const TARGET_IMAGE_PATTERN = /^korenetsacr\.azurecr\.io\/korenet\/ncd-portal:([0-9a-f]{40})$/;
const ROLLBACK_IMAGE =
  'korenetsacr.azurecr.io/korenet/ncd-portal:581fcda5ae35ea9b6c07cb7b62959b04fa249828';
const VERIFICATION_URLS = [
  'https://ncd.korenet.cloud/health',
  'https://ncd.korenet.cloud/ready',
] as const;
const IMAGE_JSON_PATH =
  'jsonpath={.spec.template.spec.containers[?(@.name=="ncd-portal")].image}';

const defaultKubectlRunner: NcdPortalKubectlRunner = (args) => {
  const proc = spawnSync('kubectl', args, {
    encoding: 'utf8',
    timeout: args.includes('rollout') ? 660_000 : 120_000,
    env: { ...process.env },
  });
  return {
    status: proc.status,
    stdout: String(proc.stdout ?? ''),
    stderr: String(proc.stderr ?? proc.error?.message ?? ''),
  };
};

const defaultHttpRunner: NcdPortalHttpRunner = (url) => {
  const proc = spawnSync('wget', ['--timeout=20', '--tries=1', '-qO-', url], {
    encoding: 'utf8',
    timeout: 25_000,
    env: { ...process.env },
  });
  return {
    status: proc.status,
    stdout: String(proc.stdout ?? ''),
    stderr: String(proc.stderr ?? proc.error?.message ?? ''),
  };
};

function tail(value: string, length = 1_000): string {
  return value.slice(-length);
}

function completed(
  correlationId: string,
  mode: 'DRY_RUN' | 'IDEMPOTENT' | 'APPLIED',
  image: string,
  detail: string,
): NcdPortalRolloutResult {
  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: JSON.stringify({ correlationId, mode, image, detail }),
    stderrTail: '',
  };
}

function failed(
  correlationId: string,
  detail: string,
  stdout = '',
): NcdPortalRolloutResult {
  return {
    status: 'FAILED',
    exitCode: 2,
    stdoutTail: JSON.stringify({ correlationId, status: 'FAILED', output: tail(stdout) }),
    stderrTail: tail(detail, 2_000),
  };
}

function exactStringArray(value: unknown, expected: readonly string[]): boolean {
  return Array.isArray(value)
    && value.length === expected.length
    && value.every((entry, index) => entry === expected[index]);
}

function validateParameters(parameters: Record<string, unknown>): string | null {
  const executionIntentObject = parameters['executionIntentObject'];
  if (
    executionIntentObject === null
    || typeof executionIntentObject !== 'object'
    || Array.isArray(executionIntentObject)
  ) {
    return 'executionIntentObject must be a separate object';
  }
  if (parameters['namespace'] !== ALLOWED_NAMESPACE) {
    return `namespace must be ${ALLOWED_NAMESPACE}`;
  }
  if (parameters['statefulSet'] !== ALLOWED_STATEFUL_SET) {
    return `statefulSet must be ${ALLOWED_STATEFUL_SET}`;
  }
  if (parameters['container'] !== ALLOWED_CONTAINER) {
    return `container must be ${ALLOWED_CONTAINER}`;
  }
  const image = parameters['image'];
  const imageMatch = typeof image === 'string' ? image.match(TARGET_IMAGE_PATTERN) : null;
  if (!imageMatch) {
    return `image must match ${IMAGE_PREFIX}<40 lowercase hex commit>`;
  }
  if (parameters['sourceCommit'] !== imageMatch[1]) {
    return 'sourceCommit must exactly match the 40-character image commit tag';
  }
  if (parameters['rollbackImage'] !== ROLLBACK_IMAGE) {
    return `rollbackImage must be ${ROLLBACK_IMAGE}`;
  }
  if (parameters['rollbackOnFailure'] !== true) {
    return 'rollbackOnFailure must be true';
  }
  if (!exactStringArray(parameters['verificationUrls'], VERIFICATION_URLS)) {
    return `verificationUrls must be ${JSON.stringify(VERIFICATION_URLS)}`;
  }
  return null;
}

function readCurrentImage(runner: NcdPortalKubectlRunner): {
  image: string;
  result: NcdPortalCommandResult;
} {
  const result = runner([
    '-n',
    ALLOWED_NAMESPACE,
    'get',
    'statefulset',
    ALLOWED_STATEFUL_SET,
    '-o',
    IMAGE_JSON_PATH,
  ]);
  return { image: result.stdout.trim(), result };
}

function setImage(runner: NcdPortalKubectlRunner, image: string): NcdPortalCommandResult {
  return runner([
    '-n',
    ALLOWED_NAMESPACE,
    'set',
    'image',
    `statefulset/${ALLOWED_STATEFUL_SET}`,
    `${ALLOWED_CONTAINER}=${image}`,
  ]);
}

function setAccess(runner: NcdPortalKubectlRunner, allowAll: boolean): NcdPortalCommandResult {
  return runner([
    '-n', ALLOWED_NAMESPACE, 'set', 'env', `statefulset/${ALLOWED_STATEFUL_SET}`,
    `--containers=${ALLOWED_CONTAINER}`,
    `AUTH_ALLOW_ALL_M365_USERS=${allowAll ? 'true' : 'false'}`,
    ...(allowAll ? ['AUTH_REQUIRE_M365_DOMAIN-'] : ['AUTH_REQUIRE_M365_DOMAIN=korenet.cloud']),
  ]);
}

function waitForRollout(runner: NcdPortalKubectlRunner): NcdPortalCommandResult {
  return runner([
    '-n',
    ALLOWED_NAMESPACE,
    'rollout',
    'status',
    `statefulset/${ALLOWED_STATEFUL_SET}`,
    '--timeout=600s',
  ]);
}

function parseResponse(
  label: string,
  result: NcdPortalCommandResult,
): { body: Record<string, unknown> | null; error: string | null } {
  if (result.status !== 0) {
    return {
      body: null,
      error: `${label} request failed: ${tail(result.stderr || result.stdout, 500)}`,
    };
  }
  try {
    const parsed: unknown = JSON.parse(result.stdout);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return { body: null, error: `${label} response must be a JSON object` };
    }
    return { body: parsed as Record<string, unknown>, error: null };
  } catch (error: unknown) {
    return {
      body: null,
      error: `${label} response was not valid JSON: ${error instanceof Error ? error.message : String(error)}`,
    };
  }
}

function verifyPublicSurface(http: NcdPortalHttpRunner): { ok: boolean; detail: string } {
  const health = parseResponse('health', http(VERIFICATION_URLS[0]));
  if (health.error || !health.body) return { ok: false, detail: health.error ?? 'health failed' };
  const service = health.body['serviceName'] ?? health.body['service'];
  if (
    health.body['status'] !== 'healthy'
    || typeof service !== 'string'
    || !service.toLowerCase().includes(ALLOWED_STATEFUL_SET)
  ) {
    return {
      ok: false,
      detail: 'health response must report status=healthy and string serviceName/service containing ncd-portal',
    };
  }

  const ready = parseResponse('ready', http(VERIFICATION_URLS[1]));
  if (ready.error || !ready.body) return { ok: false, detail: ready.error ?? 'ready failed' };
  if (
    ready.body['status'] !== 'ready'
    || ready.body['migration_ok'] !== true
    || typeof ready.body['registry_instruments'] !== 'number'
    || ready.body['registry_instruments'] <= 0
  ) {
    return {
      ok: false,
      detail: 'ready response must report status=ready, migration_ok=true, and registry_instruments>0',
    };
  }
  return { ok: true, detail: 'health and readiness verified' };
}

function rollback(runner: NcdPortalKubectlRunner): { ok: boolean; detail: string; output: string } {
  const access = setAccess(runner, false);
  const restored = setImage(runner, ROLLBACK_IMAGE);
  if (access.status !== 0 || restored.status !== 0) {
    return {
      ok: false,
      detail: `rollback mutation failed: ${tail(access.stderr || restored.stderr || restored.stdout, 500)}`,
      output: [access.stdout, restored.stdout].filter(Boolean).join('\n'),
    };
  }
  const rollout = waitForRollout(runner);
  if (rollout.status !== 0) {
    return {
      ok: false,
      detail: `rollback rollout failed: ${tail(rollout.stderr || rollout.stdout, 500)}`,
      output: [restored.stdout, rollout.stdout].filter(Boolean).join('\n'),
    };
  }
  const current = readCurrentImage(runner);
  if (current.result.status !== 0 || current.image !== ROLLBACK_IMAGE) {
    return {
      ok: false,
      detail: `rollback image verification failed: ${tail(current.result.stderr || current.image, 500)}`,
      output: [restored.stdout, rollout.stdout, current.result.stdout].filter(Boolean).join('\n'),
    };
  }
  return {
    ok: true,
    detail: `rollback succeeded to ${ROLLBACK_IMAGE}`,
    output: [restored.stdout, rollout.stdout, current.result.stdout].filter(Boolean).join('\n'),
  };
}

function failAfterMutation(
  correlationId: string,
  detail: string,
  runner: NcdPortalKubectlRunner,
  output: string,
): NcdPortalRolloutResult {
  const restored = rollback(runner);
  return failed(
    correlationId,
    `${detail}; ${restored.detail}`,
    [output, restored.output].filter(Boolean).join('\n'),
  );
}

export function dispatchNcdPortalRolloutRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  kubectlRunner: NcdPortalKubectlRunner = defaultKubectlRunner,
  httpRunner: NcdPortalHttpRunner = defaultHttpRunner,
): NcdPortalRolloutResult {
  if (runbookId !== NCD_PORTAL_ROLLOUT_RUNBOOK_ID) {
    return failed(correlationId, 'runbookId is not permitted');
  }
  const invalid = validateParameters(parameters);
  if (invalid) return failed(correlationId, invalid);

  const targetImage = parameters['image'] as string;
  const current = readCurrentImage(kubectlRunner);
  if (current.result.status !== 0) {
    return failed(
      correlationId,
      `failed to read current image: ${tail(current.result.stderr || current.result.stdout, 500)}`,
    );
  }
  if (current.image !== ROLLBACK_IMAGE && current.image !== targetImage) {
    return failed(correlationId, `refusing unexpected current image ${current.image}`);
  }

  if (parameters['dryRun'] === true || parameters['dry_run'] === true) {
    return completed(correlationId, 'DRY_RUN', current.image, `target=${targetImage}`);
  }

  const access = setAccess(kubectlRunner, true);
  if (access.status !== 0) {
    setAccess(kubectlRunner, false);
    return failed(correlationId, `set-env failed before image mutation: ${tail(access.stderr || access.stdout, 500)}`);
  }

  if (current.image === targetImage) {
    const rollout = waitForRollout(kubectlRunner);
    if (rollout.status !== 0) {
      setAccess(kubectlRunner, false);
      return failed(
        correlationId,
        `target image is already configured but rollout verification failed: ${tail(rollout.stderr || rollout.stdout, 500)}`,
        rollout.stdout,
      );
    }
    const publicCheck = verifyPublicSurface(httpRunner);
    if (!publicCheck.ok) {
      setAccess(kubectlRunner, false);
      return failed(
        correlationId,
        `target image is already configured but public verification failed: ${publicCheck.detail}`,
        rollout.stdout,
      );
    }
    return completed(correlationId, 'IDEMPOTENT', targetImage, `tenant-wide M365 access applied; ${publicCheck.detail}`);
  }

  const applied = setImage(kubectlRunner, targetImage);
  if (applied.status !== 0) {
    setAccess(kubectlRunner, false);
    return failed(
      correlationId,
      `set-image failed before mutation was established: ${tail(applied.stderr || applied.stdout, 500)}`,
      applied.stdout,
    );
  }

  const rollout = waitForRollout(kubectlRunner);
  const applyOutput = [applied.stdout, rollout.stdout].filter(Boolean).join('\n');
  if (rollout.status !== 0) {
    return failAfterMutation(
      correlationId,
      `target rollout failed: ${tail(rollout.stderr || rollout.stdout, 500)}`,
      kubectlRunner,
      applyOutput,
    );
  }

  const verifiedImage = readCurrentImage(kubectlRunner);
  if (verifiedImage.result.status !== 0 || verifiedImage.image !== targetImage) {
    return failAfterMutation(
      correlationId,
      `post-rollout image verification failed: expected ${targetImage}, got ${verifiedImage.image || '<unreadable>'}`,
      kubectlRunner,
      [applyOutput, verifiedImage.result.stdout].filter(Boolean).join('\n'),
    );
  }

  const publicCheck = verifyPublicSurface(httpRunner);
  if (!publicCheck.ok) {
    return failAfterMutation(
      correlationId,
      `public verification failed: ${publicCheck.detail}`,
      kubectlRunner,
      [applyOutput, verifiedImage.result.stdout].filter(Boolean).join('\n'),
    );
  }

  return completed(correlationId, 'APPLIED', targetImage, `tenant-wide M365 access applied; ${publicCheck.detail}`);
}