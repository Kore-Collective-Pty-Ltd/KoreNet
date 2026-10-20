import { spawnSync } from 'node:child_process';

export const API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID =
  'RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03';

export type ApiDeploymentRolloutResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

const NAMESPACE = 'korenet';
const DEPLOYMENT = 'korenet-akskoreneet-korenet-api';
const CONTAINER = 'korenet-api';
const SELECTOR = 'app.kubernetes.io/instance=korenet-akskoreneet,app.kubernetes.io/name=korenet-api';
const VECTOR_ZULU_SPC = 'korenet-api-vector-zulu-credentials';
const VECTOR_ZULU_SECRET = 'korenet-api-vector-zulu-credentials';
const AGENT_AUTH_SECRET = 'korenet-akskoreneet-korenet-api-vector-zulu-credentials';
const AGENT_AUTH_SECRET_KEY = 'AGENT_AUTH_KEY';
const IMAGE = /^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/;

function fail(message: string, exitCode = 2): ApiDeploymentRolloutResult {
  return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}

function run(args: string[], timeout: number, env: NodeJS.ProcessEnv) {
  return spawnSync('kubectl', args, {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout,
    env,
  });
}

export function readyPodAttestsImage(document: unknown, image: string, containerName = CONTAINER): boolean {
  const podList = document as {
    items?: Array<{
      status?: {
        conditions?: Array<{ type?: string; status?: string }>;
        containerStatuses?: Array<{ name?: string; ready?: boolean; imageID?: string }>;
      };
    }>;
  };
  return (podList.items ?? [])
    .filter((pod) => pod.status?.conditions?.some((condition) => condition.type === 'Ready' && condition.status === 'True'))
    .flatMap((pod) => pod.status?.containerStatuses ?? [])
    .filter((container) => container.name === containerName && container.ready === true)
    .map((container) => String(container.imageID ?? '').replace(/^docker-pullable:\/\//, ''))
    .includes(image);
}

export function dispatchApiDeploymentRolloutRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): ApiDeploymentRolloutResult {
  if (runbookId !== API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID) return fail('runbookId mismatch');
  const image = typeof parameters['image'] === 'string' ? parameters['image'].trim() : '';
  if (!IMAGE.test(image)) return fail('image must be an immutable korenetsacr korenet-api digest');
  const rollbackImage = typeof parameters['rollbackImage'] === 'string' ? parameters['rollbackImage'].trim() : '';
  if (!IMAGE.test(rollbackImage)) {
    return fail('rollbackImage must be an immutable korenetsacr korenet-api digest');
  }

  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return fail('executionIntentObject is required');
  }
  const intentObject = intent as Record<string, unknown>;
  if (
    intentObject['runbookId'] !== runbookId ||
    intentObject['requestedAction'] !== 'DEPLOY_KORENET_API' ||
    intentObject['verificationOnly'] !== false
  ) {
    return fail('executionIntentObject mismatch');
  }

  const childEnv = {
    ...process.env,
    KORENET_RUNBOOK_ID: runbookId,
    KORENET_CORRELATION_ID: correlationId,
    KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
    KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
  };

  const pods = run(['-n', NAMESPACE, 'get', 'pods', '-l', SELECTOR, '-o', 'json'], 60_000, childEnv);
  if (pods.status !== 0) {
    return fail(String(pods.stderr ?? pods.error?.message ?? 'ready pod query failed'), pods.status ?? 1);
  }
  try {
    if (!readyPodAttestsImage(JSON.parse(String(pods.stdout ?? '{}')), rollbackImage)) {
      return fail('rollbackImage is not attested by a Ready target deployment pod');
    }
  } catch (error) {
    return fail(`pod JSON invalid: ${String(error)}`);
  }

  const current = run(['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv);
  if (current.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: current.status,
      stdoutTail: String(current.stdout ?? '').slice(-3000),
      stderrTail: String(current.stderr ?? current.error?.message ?? '').slice(-3000),
    };
  }

  let replacedSpecImage = '';
  try {
    const document = JSON.parse(String(current.stdout ?? '{}')) as {
      spec?: { template?: { spec?: { containers?: Array<{ name?: string; image?: string }> } } };
    };
    replacedSpecImage = document.spec?.template?.spec?.containers?.find((item) => item.name === CONTAINER)?.image ?? '';
  } catch (error) {
    return fail(`deployment JSON invalid: ${String(error)}`);
  }
  if (!replacedSpecImage) return fail('current API image is missing');

  const plan = {
    runbookId,
    correlationId,
    namespace: NAMESPACE,
    deployment: DEPLOYMENT,
    container: CONTAINER,
    replacedSpecImage,
    rollbackImage,
    targetImage: image,
  };
  if (parameters['execute'] !== true) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({
        mode: 'DRY_RUN',
        ...plan,
        note: 'Execute with execute=true and a fresh approval envelope to apply.',
      }),
      stderrTail: '',
    };
  }

  const secretProviderPatch = JSON.stringify({
    spec: {
      secretObjects: [{
        secretName: VECTOR_ZULU_SECRET,
        type: 'Opaque',
        data: [
          { objectName: 'portal-vector-zulu-jwt-signing-secret', key: 'VECTOR_ZULU_JWT_SECRET' },
          { objectName: 'VECTOR-ZULU-LICK-KEY', key: 'VECTOR_ZULU_LICK_KEY' },
        ],
      }],
    },
  });
  const deploymentPatch = JSON.stringify({
    spec: {
      template: {
        spec: {
          containers: [{
            name: CONTAINER,
            image,
            env: [
              { name: 'VECTOR_ZULU_JWT_SECRET', valueFrom: { secretKeyRef: { name: VECTOR_ZULU_SECRET, key: 'VECTOR_ZULU_JWT_SECRET' } } },
              { name: 'VECTOR_ZULU_LICK_KEY', valueFrom: { secretKeyRef: { name: VECTOR_ZULU_SECRET, key: 'VECTOR_ZULU_LICK_KEY' } } },
              { name: 'KORENET_AGENT_AUTH_KEY', valueFrom: { secretKeyRef: { name: AGENT_AUTH_SECRET, key: AGENT_AUTH_SECRET_KEY } } },
            ],
          }],
        },
      },
    },
  });
  const secretProviderDryRun = run(
    ['-n', NAMESPACE, 'patch', 'secretproviderclass', VECTOR_ZULU_SPC, '--type=merge', '--patch', secretProviderPatch, '--dry-run=server', '-o', 'name'],
    60_000,
    childEnv,
  );
  if (secretProviderDryRun.status !== 0) {
    return fail(String(secretProviderDryRun.stderr ?? secretProviderDryRun.error?.message ?? 'SecretProviderClass server dry-run failed'), secretProviderDryRun.status ?? 1);
  }
  const deploymentDryRun = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', deploymentPatch, '--dry-run=server', '-o', 'name'],
    60_000,
    childEnv,
  );
  if (deploymentDryRun.status !== 0) {
    return fail(String(deploymentDryRun.stderr ?? deploymentDryRun.error?.message ?? 'deployment server dry-run failed'), deploymentDryRun.status ?? 1);
  }

  const reconcileSecretProvider = run(
    ['-n', NAMESPACE, 'patch', 'secretproviderclass', VECTOR_ZULU_SPC, '--type=merge', '--patch', secretProviderPatch],
    300_000,
    childEnv,
  );
  if (reconcileSecretProvider.status !== 0) {
    return fail(String(reconcileSecretProvider.stderr ?? reconcileSecretProvider.error?.message ?? 'SecretProviderClass reconciliation failed'), reconcileSecretProvider.status ?? 1);
  }
  const applyDeployment = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', deploymentPatch],
    300_000,
    childEnv,
  );
  if (applyDeployment.status !== 0) {
    return fail(String(applyDeployment.stderr ?? applyDeployment.error?.message ?? 'deployment patch failed'), applyDeployment.status ?? 1);
  }

  const rollout = run(
    ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s'],
    660_000,
    childEnv,
  );
  const verify = run(
    ['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', `jsonpath={.spec.template.spec.containers[?(@.name=="${CONTAINER}")].image}`],
    60_000,
    childEnv,
  );
  const health = spawnSync('curl', ['-fsS', '--max-time', '20', 'https://api.korenet.cloud/api/health'], {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout: 30_000,
    env: childEnv,
  });
  const liveImage = String(verify.stdout ?? '').trim();
  if (rollout.status === 0 && verify.status === 0 && liveImage === image && health.status === 0) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: `${JSON.stringify(plan)}\nliveImage=${liveImage}\nhealth=${String(health.stdout ?? '').slice(-2000)}`,
      stderrTail: '',
    };
  }

  const rollbackSet = run(
    ['-n', NAMESPACE, 'set', 'image', `deployment/${DEPLOYMENT}`, `${CONTAINER}=${rollbackImage}`],
    300_000,
    childEnv,
  );
  const rollbackRollout = run(
    ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s'],
    660_000,
    childEnv,
  );
  return {
    status: 'FAILED',
    exitCode: rollout.status ?? verify.status ?? health.status ?? 1,
    stdoutTail: `${JSON.stringify(plan)}\nliveImage=${liveImage}\nrollbackImage=${rollbackImage}\nrollbackSet=${rollbackSet.status}\nrollbackRollout=${rollbackRollout.status}`,
    stderrTail: `${String(rollout.stderr ?? '').slice(-1500)}\n${String(verify.stderr ?? '').slice(-1000)}\n${String(health.stderr ?? '').slice(-1000)}\n${String(rollbackSet.stderr ?? '').slice(-1000)}\n${String(rollbackRollout.stderr ?? '').slice(-1000)}`,
  };
}
