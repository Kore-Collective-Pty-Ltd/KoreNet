import { spawn } from 'node:child_process';

import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';

export const GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID =
  'RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001';

const REQUESTED_ACTION = 'RECOVER_KORENET_GRAPH_CLIENT_SECRET';
const ALLOWED_PARAMETER_KEYS = new Set([
  'execute',
  'executionIntentObject',
  'operatorIdentity',
  'reason',
]);

export const GRAPH_CLIENT_SECRET_RECOVERY_METADATA = Object.freeze({
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
  applicationClientId: '806affba-91cf-427b-b5bd-2442e24b4961',
  applicationObjectId: '96d81e5d-0a57-4d1a-8c57-5e52ae092b04',
  namespace: 'korenet',
  kubernetesSecret: 'korenet-secrets',
  kubernetesKey: 'MicrosoftGraph__ClientSecret',
  tenantKey: 'MicrosoftGraph__TenantId',
  clientIdKey: 'MicrosoftGraph__ClientId',
  keyVaultUrl: 'https://koreconfigsa.vault.azure.net',
  keyVaultSecret: 'microsoft-graph-client-secret',
  deployment: 'korenet-akskoreneet-sa-payment-visibility',
});

type KubernetesSecret = {
  apiVersion?: string;
  kind?: string;
  metadata?: { name?: string; namespace?: string; resourceVersion?: string };
  type?: string;
  data?: Record<string, string>;
};

export type GraphClientSecretRecoveryResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

export type KubectlRunner = (args: string[], stdin?: string) => Promise<{
  status: number;
  stdout: string;
  stderr: string;
}>;

export type GraphCredential = { keyId: string; secretText: string; expiresAt: string };
export type GraphCredentialPort = {
  validate: (secretText: string) => Promise<boolean>;
  listRecoveryCredentials: () => Promise<string[]>;
  create: () => Promise<GraphCredential>;
  remove: (keyId: string) => Promise<void>;
};
export type Delay = (milliseconds: number) => Promise<void>;
export type KeyVaultPort = {
  read: () => Promise<{ value: string; version?: string } | undefined>;
  write: (value: string) => Promise<{ version?: string }>;
};

function failure(stage: string, message: string, cleanup?: string): GraphClientSecretRecoveryResult {
  return {
    status: 'FAILED',
    exitCode: 2,
    stdoutTail: '',
    stderrTail: JSON.stringify({ stage, error: message, cleanup }),
  };
}

const defaultKubectlRunner: KubectlRunner = (args, stdin) =>
  new Promise((resolve) => {
    const child = spawn('kubectl', args, { stdio: ['pipe', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk: Buffer | string) => { stdout += String(chunk); });
    child.stderr.on('data', (chunk: Buffer | string) => { stderr += String(chunk); });
    child.on('error', (error) => resolve({ status: 1, stdout: '', stderr: error.message }));
    child.on('close', (code) => resolve({ status: code ?? 1, stdout, stderr }));
    child.stdin.end(stdin);
  });

function isNotFound(error: unknown): boolean {
  return typeof error === 'object' && error !== null &&
    'statusCode' in error && (error as { statusCode?: unknown }).statusCode === 404;
}

function defaultKeyVaultPort(credential = new DefaultAzureCredential()): KeyVaultPort {
  const client = new SecretClient(GRAPH_CLIENT_SECRET_RECOVERY_METADATA.keyVaultUrl, credential);
  return {
    read: async () => {
      try {
        const secret = await client.getSecret(GRAPH_CLIENT_SECRET_RECOVERY_METADATA.keyVaultSecret);
        if (!secret.value) return undefined;
        return { value: secret.value, version: secret.properties.version };
      } catch (error) {
        if (isNotFound(error)) return undefined;
        throw error;
      }
    },
    write: async (value) => {
      const secret = await client.setSecret(
        GRAPH_CLIENT_SECRET_RECOVERY_METADATA.keyVaultSecret,
        value,
        { contentType: 'application/x-korenet-entra-client-secret' },
      );
      return { version: secret.properties.version };
    },
  };
}

/**
 * Error carrying the Microsoft Graph failure code so callers can branch on it
 * without parsing the message text.
 */
export class GraphRequestError extends Error {
  constructor(message: string, readonly status: number, readonly code: string) {
    super(message);
    this.name = 'GraphRequestError';
  }
}

async function responseError(response: Response, operation: string): Promise<Error> {
  let code = 'unknown';
  try {
    const body = await response.json() as { error?: { code?: string } | string };
    code = typeof body.error === 'string' ? body.error : body.error?.code ?? code;
  } catch {
    // The operation and status are sufficient when the response body is not JSON.
  }
  return new GraphRequestError(
    `${operation} failed with HTTP ${response.status}; code=${code}`,
    response.status,
    code,
  );
}

function defaultGraphCredentialPort(credential = new DefaultAzureCredential()): GraphCredentialPort {
  const tokenUrl =
    `https://login.microsoftonline.com/${GRAPH_CLIENT_SECRET_RECOVERY_METADATA.tenantId}` +
    '/oauth2/v2.0/token';
  return {
    validate: async (secretText) => {
      const response = await fetch(tokenUrl, {
        method: 'POST',
        headers: { 'content-type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
          client_id: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.applicationClientId,
          client_secret: secretText,
          grant_type: 'client_credentials',
          scope: 'https://graph.microsoft.com/.default',
        }),
        signal: AbortSignal.timeout(15_000),
      });
      return response.ok;
    },
    listRecoveryCredentials: async () => {
      const token = await credential.getToken('https://graph.microsoft.com/.default');
      if (!token?.token) throw new Error('Microsoft Graph management token is unavailable');
      const response = await fetch(
        `https://graph.microsoft.com/v1.0/applications/` +
          `${GRAPH_CLIENT_SECRET_RECOVERY_METADATA.applicationObjectId}` +
          '?$select=passwordCredentials',
        {
          headers: { accept: 'application/json', authorization: `Bearer ${token.token}` },
          signal: AbortSignal.timeout(15_000),
        },
      );
      if (!response.ok) throw await responseError(response, 'Microsoft Graph credential listing');
      const body = await response.json() as {
        passwordCredentials?: Array<{ displayName?: string | null; keyId?: string }>;
      };
      return (body.passwordCredentials ?? [])
        .filter((item) => item.displayName?.startsWith('korenet-graph-recovery-'))
        .map((item) => item.keyId)
        .filter((keyId): keyId is string => Boolean(keyId));
    },
    create: async () => {
      const token = await credential.getToken('https://graph.microsoft.com/.default');
      if (!token?.token) throw new Error('Microsoft Graph management token is unavailable');
      const expiresAt = new Date(Date.now() + 365 * 24 * 60 * 60 * 1000).toISOString();
      const response = await fetch(
        `https://graph.microsoft.com/v1.0/applications/` +
          `${GRAPH_CLIENT_SECRET_RECOVERY_METADATA.applicationObjectId}/addPassword`,
        {
          method: 'POST',
          headers: {
            accept: 'application/json',
            authorization: `Bearer ${token.token}`,
            'content-type': 'application/json',
          },
          body: JSON.stringify({
            passwordCredential: {
              displayName: `korenet-graph-recovery-${new Date().toISOString().slice(0, 10)}`,
              endDateTime: expiresAt,
            },
          }),
          signal: AbortSignal.timeout(15_000),
        },
      );
      if (!response.ok) throw await responseError(response, 'Microsoft Graph addPassword');
      const created = await response.json() as {
        keyId?: string;
        secretText?: string;
        endDateTime?: string;
      };
      if (!created.keyId || !created.secretText) {
        throw new Error('Microsoft Graph addPassword returned an incomplete credential');
      }
      return {
        keyId: created.keyId,
        secretText: created.secretText,
        expiresAt: created.endDateTime ?? expiresAt,
      };
    },
    remove: async (keyId) => {
      const token = await credential.getToken('https://graph.microsoft.com/.default');
      if (!token?.token) throw new Error('Microsoft Graph management token is unavailable');
      const response = await fetch(
        `https://graph.microsoft.com/v1.0/applications/` +
          `${GRAPH_CLIENT_SECRET_RECOVERY_METADATA.applicationObjectId}/removePassword`,
        {
          method: 'POST',
          headers: {
            authorization: `Bearer ${token.token}`,
            'content-type': 'application/json',
          },
          body: JSON.stringify({ keyId }),
          signal: AbortSignal.timeout(15_000),
        },
      );
      if (!response.ok) throw await responseError(response, 'Microsoft Graph removePassword');
    },
  };
}

export function validateGraphClientSecretRecoveryParameters(
  runbookId: string,
  parameters: Record<string, unknown>,
): string | undefined {
  if (runbookId !== GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID) return 'runbookId mismatch';
  const unexpected = Object.keys(parameters).filter((key) => !ALLOWED_PARAMETER_KEYS.has(key));
  if (unexpected.length > 0) return `unsupported parameters: ${unexpected.sort().join(', ')}`;
  if (typeof parameters['operatorIdentity'] !== 'string' || parameters['operatorIdentity'].trim().length < 3) {
    return 'operatorIdentity is required';
  }
  if (typeof parameters['reason'] !== 'string' || parameters['reason'].trim().length < 10) {
    return 'reason is required';
  }
  if (parameters['execute'] !== undefined && typeof parameters['execute'] !== 'boolean') {
    return 'execute must be a boolean';
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) return 'executionIntentObject is required';
  const object = intent as Record<string, unknown>;
  if (object['runbookId'] !== runbookId) return 'executionIntentObject.runbookId mismatch';
  if (object['requestedAction'] !== REQUESTED_ACTION) {
    return `executionIntentObject.requestedAction must be ${REQUESTED_ACTION}`;
  }
  if (object['movesMoney'] !== false || object['financialExecution'] !== false) {
    return 'executionIntentObject must explicitly prohibit financial execution';
  }
  if (object['verificationOnly'] !== false) return 'executionIntentObject.verificationOnly must be false';
  return undefined;
}

function parseSecret(raw: string): KubernetesSecret {
  const secret = JSON.parse(raw) as KubernetesSecret;
  if (
    secret.kind !== 'Secret' ||
    secret.metadata?.name !== GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesSecret ||
    secret.metadata?.namespace !== GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace ||
    !secret.metadata.resourceVersion ||
    !secret.data
  ) {
    throw new Error('existing Kubernetes Secret contract is invalid');
  }
  const decode = (key: string) => Buffer.from(secret.data?.[key] ?? '', 'base64').toString('utf8');
  if (decode(GRAPH_CLIENT_SECRET_RECOVERY_METADATA.tenantKey) !== GRAPH_CLIENT_SECRET_RECOVERY_METADATA.tenantId) {
    throw new Error('Kubernetes Microsoft Graph tenant is outside the fixed scope');
  }
  if (decode(GRAPH_CLIENT_SECRET_RECOVERY_METADATA.clientIdKey) !== GRAPH_CLIENT_SECRET_RECOVERY_METADATA.applicationClientId) {
    throw new Error('Kubernetes Microsoft Graph application is outside the fixed scope');
  }
  return secret;
}

async function getCurrentSecret(kubectl: KubectlRunner): Promise<KubernetesSecret> {
  const result = await kubectl([
    '-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace,
    'get', 'secret', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesSecret,
    '-o', 'json',
  ]);
  if (result.status !== 0) throw new Error(`Kubernetes Secret read failed: ${result.stderr.slice(-1000)}`);
  return parseSecret(result.stdout);
}

async function replaceSecret(kubectl: KubectlRunner, secret: KubernetesSecret, dryRun: boolean) {
  const args = ['-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace, 'replace'];
  if (dryRun) args.push('--dry-run=server');
  args.push('-f', '-');
  return kubectl(args, JSON.stringify(secret));
}

function unrelatedKeysPreserved(
  baseline: Record<string, string>,
  current: Record<string, string>,
): boolean {
  return Object.entries(baseline).every(([key, value]) =>
    key === GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey || current[key] === value,
  );
}

function safeError(error: unknown, secretText?: string): string {
  const raw = error instanceof Error ? error.message : String(error);
  if (!secretText) return raw;
  const encoded = Buffer.from(secretText, 'utf8').toString('base64');
  return raw.split(secretText).join('[REDACTED]').split(encoded).join('[REDACTED]');
}

async function waitForCredentialValidation(
  graph: GraphCredentialPort,
  secretText: string,
  delay: Delay,
): Promise<boolean> {
  for (let attempt = 1; attempt <= VALIDATION_ATTEMPTS; attempt += 1) {
    if (await graph.validate(secretText)) return true;
    if (attempt < VALIDATION_ATTEMPTS) await delay(VALIDATION_INTERVAL_MS);
  }
  return false;
}

const CONCURRENCY_VIOLATION_CODE = 'Directory_ConcurrencyViolation';
const CONCURRENCY_RETRY_ATTEMPTS = 5;
const CONCURRENCY_RETRY_BASE_MS = 2_000;

// A freshly minted Entra secret is not usable the instant addPassword returns.
// 60s proved too short in production; the exact propagation time is unmeasured,
// so this is a wider bound rather than a tuned one.
const VALIDATION_ATTEMPTS = 36;
const VALIDATION_INTERVAL_MS = 5_000;

function isConcurrencyViolation(error: unknown): boolean {
  if (error instanceof GraphRequestError) return error.code === CONCURRENCY_VIOLATION_CODE;
  // Injected ports in tests raise plain Errors; fall back to the rendered code.
  return error instanceof Error && error.message.includes(CONCURRENCY_VIOLATION_CODE);
}

/**
 * Entra applies optimistic concurrency to the application object, so consecutive
 * credential writes race their own replication and fail with HTTP 409
 * Directory_ConcurrencyViolation. The condition is transient, so retry it with a
 * linear backoff rather than aborting the recovery midway and leaving the
 * application without a usable credential.
 */
async function withConcurrencyRetry<T>(
  operation: () => Promise<T>,
  delay: Delay,
): Promise<T> {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await operation();
    } catch (error) {
      if (attempt >= CONCURRENCY_RETRY_ATTEMPTS || !isConcurrencyViolation(error)) throw error;
      await delay(CONCURRENCY_RETRY_BASE_MS * attempt);
    }
  }
}

export async function dispatchGraphClientSecretRecoveryRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  kubectl: KubectlRunner = defaultKubectlRunner,
  graph: GraphCredentialPort = defaultGraphCredentialPort(),
  keyVault: KeyVaultPort = defaultKeyVaultPort(),
  delay: Delay = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
): Promise<GraphClientSecretRecoveryResult> {
  const validationError = validateGraphClientSecretRecoveryParameters(runbookId, parameters);
  if (validationError) return failure('parameter-validation', validationError);

  let stage = 'preflight';
  let secretText: string | undefined;
  let createdCredential: GraphCredential | undefined;
  let persistedToKeyVault = false;
  let orphanCredentialsRemoved = 0;
  try {
    const baseline = await getCurrentSecret(kubectl);
    const stored = await keyVault.read();
    const storedValid = Boolean(stored?.value && await graph.validate(stored.value));

    if (parameters['execute'] !== true) {
      const preflight = await replaceSecret(kubectl, baseline, true);
      if (preflight.status !== 0) {
        return failure('kubernetes-server-dry-run', preflight.stderr.slice(-1000));
      }
      return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify({
          eventType: 'korenet.graph-client-secret.recovery',
          correlationId,
          mode: 'DRY_RUN',
          rotationRequired: !storedValid,
          sourceSecretName: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.keyVaultSecret,
          sourceVersion: stored?.version,
          targetKey: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey,
          deployment: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.deployment,
          secretValuesExposed: false,
          workloadsRestarted: false,
        }),
        stderrTail: '',
      };
    }

    if (storedValid && stored) {
      secretText = stored.value;
    } else {
      stage = 'orphan-credential-reconciliation';
      const orphanCredentialIds = await graph.listRecoveryCredentials();
      for (const keyId of orphanCredentialIds) {
        await withConcurrencyRetry(() => graph.remove(keyId), delay);
        orphanCredentialsRemoved += 1;
      }
      stage = 'entra-add-password';
      createdCredential = await withConcurrencyRetry(() => graph.create(), delay);
      secretText = createdCredential.secretText;
      // addPassword returns secretText once, so persist before validating: a
      // credential that is merely still propagating stays recoverable instead of
      // being discarded and reminted on the next run.
      stage = 'key-vault-write';
      await keyVault.write(secretText);
      persistedToKeyVault = true;
      stage = 'new-credential-validation';
      if (!await waitForCredentialValidation(graph, secretText, delay)) {
        throw new Error('new Microsoft Graph credential failed token validation');
      }
    }

    const encoded = Buffer.from(secretText, 'utf8').toString('base64');
    const desired = JSON.parse(JSON.stringify(baseline)) as KubernetesSecret;
    desired.data = { ...desired.data, [GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey]: encoded };

    stage = 'kubernetes-server-dry-run';
    const dryRun = await replaceSecret(kubectl, desired, true);
    if (dryRun.status !== 0) throw new Error(dryRun.stderr.slice(-1000));
    stage = 'kubernetes-secret-replace';
    const applied = await replaceSecret(kubectl, desired, false);
    if (applied.status !== 0) throw new Error(applied.stderr.slice(-1000));

    stage = 'kubernetes-secret-verification';
    const verified = await getCurrentSecret(kubectl);
    const verifiedData = verified.data ?? {};
    if (
      verifiedData[GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey] !== encoded ||
      !unrelatedKeysPreserved(baseline.data ?? {}, verifiedData)
    ) {
      const current = await getCurrentSecret(kubectl);
      if (baseline.metadata && current.metadata) baseline.metadata.resourceVersion = current.metadata.resourceVersion;
      const rollback = await replaceSecret(kubectl, baseline, false);
      throw new Error(`post-apply verification failed; kubernetesRollbackStatus=${rollback.status}`);
    }

    stage = 'deployment-restart';
    const restart = await kubectl([
      '-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace,
      'rollout', 'restart', `deployment/${GRAPH_CLIENT_SECRET_RECOVERY_METADATA.deployment}`,
    ]);
    if (restart.status !== 0) throw new Error(restart.stderr.slice(-1000));
    stage = 'deployment-rollout';
    const rollout = await kubectl([
      '-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace,
      'rollout', 'status', `deployment/${GRAPH_CLIENT_SECRET_RECOVERY_METADATA.deployment}`,
      '--timeout=300s',
    ]);
    if (rollout.status !== 0) throw new Error(rollout.stderr.slice(-1000));

    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({
        eventType: 'korenet.graph-client-secret.recovery',
        correlationId,
        mode: 'EXECUTE',
        credentialCreated: Boolean(createdCredential),
        credentialKeyId: createdCredential?.keyId,
        credentialExpiresAt: createdCredential?.expiresAt,
        orphanCredentialsRemoved,
        keyVaultPersisted: persistedToKeyVault,
        secretVerified: true,
        unrelatedKeysPreserved: true,
        secretValuesExposed: false,
        restarted: [GRAPH_CLIENT_SECRET_RECOVERY_METADATA.deployment],
      }),
      stderrTail: '',
    };
  } catch (error) {
    let cleanup: string | undefined;
    if (createdCredential && !persistedToKeyVault) {
      try {
        await graph.remove(createdCredential.keyId);
        cleanup = 'unpersisted Entra credential removed';
      } catch (cleanupError) {
        cleanup = `credential cleanup failed: ${safeError(cleanupError, secretText)}`;
      }
    } else if (persistedToKeyVault) {
      cleanup = 'credential retained in Key Vault for idempotent retry';
    }
    return failure(stage, safeError(error, secretText), cleanup);
  }
}
