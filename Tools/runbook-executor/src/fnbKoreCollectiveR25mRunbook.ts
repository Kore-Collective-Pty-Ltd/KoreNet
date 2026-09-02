import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';

export const FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID = 'RB-FNB-KORE-COLLECTIVE-R25M-001';
export const FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID = 'FNB-ZAR-VAULT-TREASURY-627921';
export const FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID = '62792142095';
export const FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID = '63193789155';
export const FNB_KORE_COLLECTIVE_AMOUNT = '25000000.00';
export const FNB_KORE_COLLECTIVE_REFERENCE = 'KORE COLLECTIVE TREASURY FUNDING';

export type FnbKoreCollectiveConfig = {
  apiBaseUrl: string;
  apiToken?: string;
  allowedHosts: string[];
  timeoutMs: number;
  keyVaultUrl?: string;
  apiTokenSecretName?: string;
};

export type FnbKoreCollectiveRequest = (
  url: URL,
  init: RequestInit,
) => Promise<{ status: number; body: string }>;

export type FnbKoreCollectiveR25mResult = {
  status: 'COMPLETED';
  runbookId: typeof FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: false;
  movementExecuted: true;
  bankInstructionSent: true;
  paymentOrSettlementTriggered: true;
  executionStatus: 'COMPLETED';
  sourceVaultId: typeof FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID;
  treasuryAccountId: typeof FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID;
  corporateAccountId: typeof FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID;
  amount: typeof FNB_KORE_COLLECTIVE_AMOUNT;
  currency: 'ZAR';
  reference: typeof FNB_KORE_COLLECTIVE_REFERENCE;
  leg1TransferId: string;
  leg2TransferId: string;
};

type ExecuteOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
  config?: FnbKoreCollectiveConfig;
  request?: FnbKoreCollectiveRequest;
};

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

export function loadFnbKoreCollectiveConfig(): FnbKoreCollectiveConfig {
  const timeoutMs = Number(process.env['FNB_KORE_COLLECTIVE_API_TIMEOUT_MS'] ?? '330000');
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 360000) {
    throw new Error('FNB_KORE_COLLECTIVE_API_TIMEOUT_MS must be an integer between 1000 and 360000');
  }
  return {
    apiBaseUrl: process.env['FNB_KORE_COLLECTIVE_API_BASE_URL']?.trim()
      || 'http://korenet-api.default.svc.cluster.local:8080',
    apiToken: process.env['FNB_KORE_COLLECTIVE_API_TOKEN']?.trim() || undefined,
    allowedHosts: (process.env['FNB_KORE_COLLECTIVE_ALLOWED_HOSTS']
      || 'korenet-api.default.svc.cluster.local')
      .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
    timeoutMs,
    keyVaultUrl: process.env['FNB_KORE_COLLECTIVE_KEY_VAULT_URL']?.trim()
      || 'https://koreconfigsa.vault.azure.net',
    apiTokenSecretName: process.env['FNB_KORE_COLLECTIVE_API_TOKEN_SECRET_NAME']?.trim()
      || 'KORENET-PROD-TOKEN',
  };
}

async function resolveApiToken(config: FnbKoreCollectiveConfig): Promise<string> {
  if (config.apiToken?.trim()) return config.apiToken.trim();
  const keyVaultUrl = requiredString(config.keyVaultUrl, 'FNB keyVaultUrl');
  const secretName = requiredString(config.apiTokenSecretName, 'FNB apiTokenSecretName');
  const secret = await new SecretClient(keyVaultUrl, new DefaultAzureCredential()).getSecret(secretName);
  if (!secret.value?.trim()) throw new Error(`Key Vault secret ${secretName} has no value`);
  return secret.value.trim();
}

function validateBaseUrl(config: FnbKoreCollectiveConfig): URL {
  const url = new URL(config.apiBaseUrl.endsWith('/') ? config.apiBaseUrl : `${config.apiBaseUrl}/`);
  const internalHttp = url.protocol === 'http:' && url.hostname.endsWith('.svc.cluster.local');
  if (url.protocol !== 'https:' && !internalHttp) {
    throw new Error('FNB Kore Collective API base URL must use HTTPS or in-cluster HTTP');
  }
  if (!config.allowedHosts.includes(url.hostname.toLowerCase())) {
    throw new Error('FNB Kore Collective API host is not allowlisted');
  }
  return url;
}

function parseResponse(body: string): Record<string, unknown> {
  let parsed: unknown;
  try {
    parsed = JSON.parse(body) as unknown;
  } catch {
    throw new Error('FNB Kore Collective response is malformed JSON');
  }
  return requiredObject(parsed, 'FNB Kore Collective response');
}

export async function executeFnbKoreCollectiveR25m(
  options: ExecuteOptions,
): Promise<FnbKoreCollectiveR25mResult> {
  const { parameters, correlationId } = options;
  const expected: Record<string, string> = {
    sourceVaultId: FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
    treasuryAccountId: FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
    corporateAccountId: FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
    amount: FNB_KORE_COLLECTIVE_AMOUNT,
    currency: 'ZAR',
    reference: FNB_KORE_COLLECTIVE_REFERENCE,
  };
  for (const [name, value] of Object.entries(expected)) {
    if (requiredString(parameters[name], name) !== value) throw new Error(`${name} must be ${value}`);
  }
  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID) {
    throw new Error('executionIntentObject.runbookId mismatch');
  }
  if (intent['requestedAction'] !== 'EXECUTE_FNB_KORE_COLLECTIVE_R25M_INTERNAL_TRANSFER') {
    throw new Error('executionIntentObject.requestedAction mismatch');
  }
  if (intent['verificationOnly'] !== false) throw new Error('executionIntentObject.verificationOnly must be false');

  const config = options.config ?? loadFnbKoreCollectiveConfig();
  if (config.allowedHosts.length === 0) throw new Error('FNB Kore Collective allowed host list is empty');
  const request = options.request ?? (async (url: URL, init: RequestInit) => {
    const response = await fetch(url, init);
    return { status: response.status, body: await response.text() };
  });
  const token = await resolveApiToken(config);
  const response = await request(
    new URL('api/v1/fnb/treasury/execute-bound-flow', validateBaseUrl(config)),
    {
      method: 'POST',
      headers: {
        authorization: `Bearer ${token}`,
        accept: 'application/json',
        'content-type': 'application/json',
        'x-correlation-id': correlationId,
      },
      body: JSON.stringify({
        vaultId: FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
        expectedTreasuryAccountId: FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
        expectedCorporateAccountId: FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
        amount: FNB_KORE_COLLECTIVE_AMOUNT,
        currency: 'ZAR',
        reference: FNB_KORE_COLLECTIVE_REFERENCE,
        idempotencyKey: correlationId,
        initiatedBy: 'mcp-runbook-executor',
      }),
      signal: AbortSignal.timeout(config.timeoutMs),
    },
  );
  if (response.status < 200 || response.status >= 300) {
    throw new Error(`FNB Kore Collective bound transfer failed with HTTP ${response.status}`);
  }
  const result = parseResponse(response.body);
  if (result['success'] !== true || result['status'] !== 'COMPLETED' || result['flowId'] !== correlationId) {
    throw new Error('FNB Kore Collective response did not confirm the bound flow');
  }
  const leg1TransferId = requiredString(result['leg1TransferId'], 'leg1TransferId');
  const leg2TransferId = requiredString(result['leg2TransferId'], 'leg2TransferId');
  return {
    status: 'COMPLETED', runbookId: FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID, correlationId,
    executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: true,
    bankInstructionSent: true, paymentOrSettlementTriggered: true, executionStatus: 'COMPLETED',
    sourceVaultId: FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
    treasuryAccountId: FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
    corporateAccountId: FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
    amount: FNB_KORE_COLLECTIVE_AMOUNT, currency: 'ZAR', reference: FNB_KORE_COLLECTIVE_REFERENCE,
    leg1TransferId, leg2TransferId,
  };
}