import { spawnSync } from 'node:child_process';

export const API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID =
  'RB-KORENET-API-GRAPH-SECRET-REFERENCES-REPAIR-001';

export type ApiGraphSecretReferenceRepairResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

const NAMESPACE = 'korenet';
const DEPLOYMENT = 'korenet-akskoreneet-korenet-api';
const CONTAINER = 'korenet-api';
const SECRET = 'korenet-secrets';
const PUBLIC_HEALTH_URL = 'https://api.korenet.cloud/api/health';
const GRAPH_REFERENCES = [
  { name: 'MicrosoftGraph__TenantId', key: 'MicrosoftGraph__TenantId' },
  { name: 'MicrosoftGraph__ClientId', key: 'MicrosoftGraph__ClientId' },
  { name: 'MicrosoftGraph__ClientSecret', key: 'MicrosoftGraph__ClientSecret' },
] as const;

function fail(message: string, exitCode = 2): ApiGraphSecretReferenceRepairResult {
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

type EnvironmentEntry = {
  name?: string;
  value?: string;
  valueFrom?: unknown;
};

export function graphSecretKeysArePopulated(document: unknown): boolean {
  const secret = document as { data?: Record<string, string> };
  return GRAPH_REFERENCES.every(({ key }) => {
    const encoded = secret.data?.[key];
    if (!encoded) return false;
    try {
      return Buffer.from(encoded, 'base64').length > 0;
    } catch {
      return false;
    }
  });
}

export function graphReferencesMatch(document: unknown): boolean {
  const deployment = document as {
    spec?: { template?: { spec?: { containers?: Array<{ name?: string; env?: EnvironmentEntry[] }> } } };
  };
  const env = deployment.spec?.template?.spec?.containers
    ?.find((container) => container.name === CONTAINER)?.env ?? [];
  return GRAPH_REFERENCES.every(({ name, key }) => {
    const entry = env.find((item) => item.name === name) as {
      valueFrom?: { secretKeyRef?: { name?: string; key?: string; optional?: boolean } };
    } | undefined;
    return entry?.valueFrom?.secretKeyRef?.name === SECRET &&
      entry.valueFrom.secretKeyRef.key === key &&
      entry.valueFrom.secretKeyRef.optional !== true;
  });
}

export function dispatchApiGraphSecretReferenceRepairRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): ApiGraphSecretReferenceRepairResult {
  if (runbookId !== API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID) return fail('runbookId mismatch');
  const unexpected = Object.keys(parameters).filter(
    (key) => key !== 'execute' && key !== 'executionIntentObject',
  );
  if (unexpected.length > 0) return fail(`unexpected parameters: ${unexpected.join(',')}`);

  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return fail('executionIntentObject is required');
  }
  const intentObject = intent as Record<string, unknown>;
  if (
    intentObject['runbookId'] !== runbookId ||
    intentObject['requestedAction'] !== 'REPAIR_KORENET_API_GRAPH_SECRET_REFERENCES' ||
    intentObject['verificationOnly'] !== false ||
    intentObject['movesMoney'] !== false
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
  const secretResult = run(['-n', NAMESPACE, 'get', 'secret', SECRET, '-o', 'json'], 60_000, childEnv);
  if (secretResult.status !== 0) {
    return fail(String(secretResult.stderr ?? secretResult.error?.message ?? 'secret metadata query failed'), secretResult.status ?? 1);
  }
  try {
    if (!graphSecretKeysArePopulated(JSON.parse(String(secretResult.stdout ?? '{}')))) {
      return fail('required MicrosoftGraph secret keys are missing or empty');
    }
  } catch (error) {
    return fail(`secret JSON invalid: ${String(error)}`);
  }

  const currentResult = run(['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv);
  if (currentResult.status !== 0) {
    return fail(String(currentResult.stderr ?? currentResult.error?.message ?? 'deployment query failed'), currentResult.status ?? 1);
  }

  let previousGraphEnvironment: EnvironmentEntry[];
  try {
    const document = JSON.parse(String(currentResult.stdout ?? '{}')) as {
      spec?: { template?: { spec?: { containers?: Array<{ name?: string; env?: EnvironmentEntry[] }> } } };
    };
    const env = document.spec?.template?.spec?.containers
      ?.find((container) => container.name === CONTAINER)?.env;
    if (!env) return fail('target container environment is missing');
    previousGraphEnvironment = GRAPH_REFERENCES.map(({ name }) => {
      const entry = env.find((item) => item.name === name);
      if (!entry) throw new Error(`existing ${name} environment entry is missing`);
      return entry;
    });
  } catch (error) {
    return fail(`deployment JSON invalid: ${String(error)}`);
  }

  const repairedEnvironment = GRAPH_REFERENCES.map(({ name, key }) => ({
    name,
    valueFrom: { secretKeyRef: { name: SECRET, key, optional: false } },
  }));
  const patchFor = (env: EnvironmentEntry[]) => JSON.stringify({
    spec: { template: { spec: { containers: [{ name: CONTAINER, env }] } } },
  });
  const repairPatch = patchFor(repairedEnvironment);
  const rollbackPatch = patchFor(previousGraphEnvironment);
  const dryRun = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', repairPatch, '--dry-run=server', '-o', 'name'],
    60_000,
    childEnv,
  );
  if (dryRun.status !== 0) {
    return fail(String(dryRun.stderr ?? dryRun.error?.message ?? 'deployment server dry-run failed'), dryRun.status ?? 1);
  }

  const plan = {
    mode: parameters['execute'] === true ? 'EXECUTE' : 'DRY_RUN',
    runbookId,
    correlationId,
    namespace: NAMESPACE,
    deployment: DEPLOYMENT,
    container: CONTAINER,
    secret: SECRET,
    keys: GRAPH_REFERENCES.map(({ key }) => key),
  };
  if (parameters['execute'] !== true) {
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify(plan), stderrTail: '' };
  }

  const apply = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', repairPatch],
    300_000,
    childEnv,
  );
  if (apply.status !== 0) {
    return fail(String(apply.stderr ?? apply.error?.message ?? 'deployment patch failed'), apply.status ?? 1);
  }
  const rollout = run(
    ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s'],
    660_000,
    childEnv,
  );
  const verify = run(['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv);
  let referencesVerified = false;
  try {
    referencesVerified = verify.status === 0 && graphReferencesMatch(JSON.parse(String(verify.stdout ?? '{}')));
  } catch {
    referencesVerified = false;
  }
  const health = spawnSync('curl', ['-fsS', '--max-time', '20', PUBLIC_HEALTH_URL], {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout: 30_000,
    env: childEnv,
  });
  if (rollout.status === 0 && referencesVerified && health.status === 0) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: `${JSON.stringify(plan)}\nreferencesVerified=true\nhealth=${String(health.stdout ?? '').slice(-2000)}`,
      stderrTail: '',
    };
  }

  const rollback = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', rollbackPatch],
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
    stdoutTail: `${JSON.stringify(plan)}\nreferencesVerified=${referencesVerified}\nrollback=${rollback.status}\nrollbackRollout=${rollbackRollout.status}`,
    stderrTail: `${String(rollout.stderr ?? '').slice(-1500)}\n${String(verify.stderr ?? '').slice(-1000)}\n${String(health.stderr ?? '').slice(-1000)}\n${String(rollback.stderr ?? '').slice(-1000)}\n${String(rollbackRollout.stderr ?? '').slice(-1000)}`,
  };
}