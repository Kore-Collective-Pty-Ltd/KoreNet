import { spawn } from 'node:child_process';
import { spawnSync } from 'node:child_process';
import path from 'node:path';

export const INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID =
  'RB-INVESTEC-PB-SECRET-PROVISION-001';

const REQUESTED_ACTION = 'ACTIVATE_INVESTEC_PB_SECRET_PROJECTION';
const ALLOWED_PARAMETER_KEYS = new Set([
  'execute',
  'executionIntentObject',
  'operatorIdentity',
  'reason',
]);

export const INVESTEC_PB_ACTIVATION_METADATA = Object.freeze({
  namespace: 'default',
  deployment: 'investec-pb',
  container: 'investec-pb',
  serviceAccount: 'investec-pb',
  secretProviderClass: 'investec-pb-spc',
  kubernetesSecret: 'investec-pb-secrets',
  keyVaultName: 'koreconfigsa',
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
  userAssignedIdentityClientId: '71ab2b92-a0c1-4c66-a3c7-868df99a822b',
  csiDriver: 'secrets-store.csi.k8s.io',
  keyVaultObjects: Object.freeze([
    'investec-client-id',
    'investec-client-secret',
    'investec-api-key',
  ]),
});

export type InvestecPbSecretProvisionResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

export type InvestecPbProcessRunner = (
  command: string,
  args: string[],
  options: { env: NodeJS.ProcessEnv; timeoutMs: number },
) => Promise<InvestecPbSecretProvisionResult>;

function failure(message: string): InvestecPbSecretProvisionResult {
  return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}

const defaultRunner: InvestecPbProcessRunner = (command, args, options) =>
  new Promise((resolve) => {
    const child = spawn(command, args, {
      env: options.env,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stdout = '';
    let stderr = '';
    const timer = setTimeout(() => child.kill('SIGKILL'), options.timeoutMs);
    child.stdout?.on('data', (chunk: Buffer | string) => { stdout += String(chunk); });
    child.stderr?.on('data', (chunk: Buffer | string) => { stderr += String(chunk); });
    child.on('error', (error) => {
      clearTimeout(timer);
      resolve(failure(error.message));
    });
    child.on('close', (code) => {
      clearTimeout(timer);
      resolve({
        status: code === 0 ? 'COMPLETED' : 'FAILED',
        exitCode: code,
        stdoutTail: stdout.slice(-8000),
        stderrTail: stderr.slice(-3000),
      });
    });
  });

export function validateInvestecPbSecretProvisionParameters(
  runbookId: string,
  parameters: Record<string, unknown>,
): string | undefined {
  if (runbookId !== INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID) return 'runbookId mismatch';
  const unexpected = Object.keys(parameters).filter((key) => !ALLOWED_PARAMETER_KEYS.has(key));
  if (unexpected.length > 0) {
    return `unsupported parameters cannot override fixed activation metadata: ${unexpected.sort().join(', ')}`;
  }
  if (
    typeof parameters['operatorIdentity'] !== 'string' ||
    parameters['operatorIdentity'].trim().length < 3
  ) {
    return 'operatorIdentity is required';
  }
  if (typeof parameters['reason'] !== 'string' || parameters['reason'].trim().length < 10) {
    return 'reason is required';
  }
  if (parameters['execute'] !== undefined && typeof parameters['execute'] !== 'boolean') {
    return 'execute must be a boolean';
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return 'executionIntentObject is required';
  }
  const object = intent as Record<string, unknown>;
  if (object['runbookId'] !== INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID) {
    return 'executionIntentObject.runbookId mismatch';
  }
  if (object['requestedAction'] !== REQUESTED_ACTION) {
    return `executionIntentObject.requestedAction must be ${REQUESTED_ACTION}`;
  }
  if (object['movesMoney'] !== false || object['financialExecution'] !== false) {
    return 'executionIntentObject must explicitly prohibit financial execution';
  }
  if (object['quorumRequired'] !== true) {
    return 'executionIntentObject.quorumRequired must be true';
  }
  return undefined;
}

export async function dispatchInvestecPbSecretProvisionRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  runner: typeof spawnSync = spawnSync,
): InvestecPbSecretProvisionResult {
  const validationError = validateInvestecPbSecretProvisionParameters(runbookId, parameters);
  if (validationError) return failure(validationError);

  const scriptPath = path.join(
    process.env['REPO_ROOT'] ?? process.cwd(),
    'Scripts',
    'rb_investec_pb_secret_provision_001.py',
  );
  const processResult = runner('python3', [scriptPath], {
    encoding: 'utf8',
    timeout: 900_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_QUORUM_REQUEST_PATH: path.join(
        process.env['REPO_ROOT'] ?? process.cwd(),
        'docs', 'runbooks', 'registration',
        'QUORUM_REQUEST_RB-INVESTEC-PB-SECRET-PROVISION-001.json',
      ),
    },
  });
    },
  });
  return {
    status: processResult.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: processResult.status,
    stdoutTail: (processResult.stdout ?? '').slice(-8000),
    stderrTail: (processResult.stderr ?? '').slice(-3000),
  };
}