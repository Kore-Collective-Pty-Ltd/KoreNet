// RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001 — Wells Fargo on-us ACH submission.
//
// Unlike the manual-settlement recorders, this DOES submit a bank instruction:
// it posts to api/wells-fargo-ach/vault-to-account, which escrows the amount,
// calls Wells Fargo's ACH API, and releases the escrow if the bank rejects.
// Every identifier in the result comes from Wells Fargo — this code mints none
// and fails closed if the bank's response is incomplete.

import {
  DEFAULT_API_JWT_SIGNING_KEY_FILE,
  resolveApiServiceToken,
} from './apiServiceAuth';

export const MLG_IOLTA_WF_ACH_RUNBOOK_ID = 'RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001';

export const MLG_IOLTA_WF_SOURCE_VAULT_ID = 'WELLSFARGO-INST-100B';
export const MLG_IOLTA_WF_SOURCE_ACCOUNT_ID = 'SOV-WFBIUS6S-4942680135';
export const MLG_IOLTA_WF_ORDERING_CUSTOMER = 'Kore Collective Pty Ltd';

export const MLG_IOLTA_WF_BENEFICIARY_VAULT_ID = 'WFBIUS6S_MLG_IOLTA_TRUST';
export const MLG_IOLTA_WF_BENEFICIARY_NAME = 'Media Law Group Inc IOLTA Attorney Trust Account';
export const MLG_IOLTA_WF_BENEFICIARY_ACCOUNT_SUFFIX = '8850';
// Wells Fargo's ACH routing, not its wire routing (121000248). Carried from the
// superseded ACH runbook; an earlier draft of this file used the wire number.
export const MLG_IOLTA_WF_ACH_ROUTING = '125008547';

export const MLG_IOLTA_WF_AMOUNT = '777777.77';
export const MLG_IOLTA_WF_CURRENCY = 'USD';
export const MLG_IOLTA_WF_REFERENCE = 'KORE COLLECTIVE LEGAL FEES AND PROPERTY';

// At USD 777,777.77 this is under the NACHA same-day cap of USD 1,000,000, so
// SAME_DAY would now be accepted. STANDARD is what the runbook approves, and the
// approved value is what gets sent.
export const MLG_IOLTA_WF_SETTLEMENT_SPEED = 'STANDARD';

export const MLG_IOLTA_WF_DEFAULT_ENDPOINT_PATH = 'api/wells-fargo-ach/vault-to-account';

export type MlgIoltaWfAchConfig = {
  apiBaseUrl: string;
  endpointPath: string;
  apiToken?: string;
  allowedHosts: string[];
  timeoutMs: number;
  jwtSigningKeyFile: string;
};

export type MlgIoltaWfAchRequest = (
  url: URL,
  init: RequestInit,
) => Promise<{ status: number; body: string }>;

export type MlgIoltaWfAchResult = {
  status: 'SUBMITTED';
  runbookId: typeof MLG_IOLTA_WF_ACH_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: false;
  movementExecuted: true;
  bankInstructionSent: true;
  executionStatus: 'SUBMITTED';
  sourceVaultId: typeof MLG_IOLTA_WF_SOURCE_VAULT_ID;
  orderingCustomer: typeof MLG_IOLTA_WF_ORDERING_CUSTOMER;
  beneficiaryName: typeof MLG_IOLTA_WF_BENEFICIARY_NAME;
  amount: typeof MLG_IOLTA_WF_AMOUNT;
  currency: typeof MLG_IOLTA_WF_CURRENCY;
  settlementSpeed: typeof MLG_IOLTA_WF_SETTLEMENT_SPEED;
  // All bank-issued. None of these are generated here.
  paymentId: string;
  traceNumber: string;
  escrowId: string;
  bankStatus: string;
  operationKoreId: string;
  // ACH returns can arrive for five business days, so submission is not finality.
  creditFinal: false;
  returnWindowDays: 5;
};

type ExecuteOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
  config?: MlgIoltaWfAchConfig;
  request?: MlgIoltaWfAchRequest;
};

// A bank reference shaped like a local timestamp is what the removed
// WF-PAY-/WF-TRC- fallbacks produced. Reject them even if a caller replays one.
const FABRICATED_REFERENCE = /^(WF-PAY-|WF-TRC-|ACH-|FEDWIRE-|FW-)\d{6,}/i;

const PLACEHOLDER_VALUES = new Set([
  'pending', 'tbd', 'tba', 'n/a', 'na', 'none', 'null', 'unknown', 'unavailable',
  'awaiting', 'processing', 'test', 'placeholder', 'xxx', 'xxxx', '0', '-', '--',
]);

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

function bankIssued(value: unknown, name: string): string {
  const raw = requiredString(value, name);
  if (PLACEHOLDER_VALUES.has(raw.toLowerCase())) {
    throw new Error(`${name} is a placeholder, not a bank-issued value`);
  }
  if (FABRICATED_REFERENCE.test(raw)) {
    throw new Error(`${name} matches a locally-generated reference pattern and is not bank-issued`);
  }
  return raw;
}

export function loadMlgIoltaWfAchConfig(): MlgIoltaWfAchConfig {
  const timeoutMs = Number(process.env['MLG_IOLTA_WF_ACH_API_TIMEOUT_MS'] ?? '60000');
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 360000) {
    throw new Error('MLG_IOLTA_WF_ACH_API_TIMEOUT_MS must be an integer between 1000 and 360000');
  }
  return {
    apiBaseUrl: process.env['MLG_IOLTA_WF_ACH_API_BASE_URL']?.trim()
      || 'http://korenet-api.default.svc.cluster.local:8080',
    endpointPath: process.env['MLG_IOLTA_WF_ACH_ENDPOINT_PATH']?.trim()
      || MLG_IOLTA_WF_DEFAULT_ENDPOINT_PATH,
    apiToken: process.env['MLG_IOLTA_WF_ACH_API_TOKEN']?.trim() || undefined,
    allowedHosts: (process.env['MLG_IOLTA_WF_ACH_ALLOWED_HOSTS']
      || 'korenet-api.default.svc.cluster.local')
      .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
    timeoutMs,
    jwtSigningKeyFile: process.env['MLG_IOLTA_WF_ACH_JWT_SIGNING_KEY_FILE']?.trim()
      || process.env['MLG_IOLTA_WF_ACH_JWT_SECRET_FILE']?.trim()
      || DEFAULT_API_JWT_SIGNING_KEY_FILE,
  };
}

function resolveApiToken(config: MlgIoltaWfAchConfig): string {
  return resolveApiServiceToken(
    config.apiToken, config.jwtSigningKeyFile, 'MLG IOLTA Wells Fargo ACH API signing key',
  );
}

function validateBaseUrl(config: MlgIoltaWfAchConfig): URL {
  let url: URL;
  try {
    url = new URL(config.apiBaseUrl.endsWith('/') ? config.apiBaseUrl : `${config.apiBaseUrl}/`);
  } catch {
    throw new Error('MLG_IOLTA_WF_ACH_API_BASE_URL must be a valid absolute URL');
  }
  const internalHttp = url.protocol === 'http:' && url.hostname.endsWith('.svc.cluster.local');
  if (url.protocol !== 'https:' && !internalHttp) {
    throw new Error('MLG IOLTA Wells Fargo ACH API base URL must use HTTPS or in-cluster HTTP');
  }
  if (!config.allowedHosts.includes(url.hostname.toLowerCase())) {
    throw new Error('MLG IOLTA Wells Fargo ACH API host is not allowlisted');
  }
  return url;
}

function parseResponse(body: string): Record<string, unknown> {
  let parsed: unknown;
  try {
    parsed = JSON.parse(body) as unknown;
  } catch {
    throw new Error('MLG IOLTA Wells Fargo ACH response is malformed JSON');
  }
  return requiredObject(parsed, 'MLG IOLTA Wells Fargo ACH response');
}

export async function executeMlgIoltaWfAch(
  options: ExecuteOptions,
): Promise<MlgIoltaWfAchResult> {
  const { parameters, correlationId } = options;

  const expected: Record<string, string> = {
    sourceVaultId: MLG_IOLTA_WF_SOURCE_VAULT_ID,
    sourceAccountId: MLG_IOLTA_WF_SOURCE_ACCOUNT_ID,
    orderingCustomer: MLG_IOLTA_WF_ORDERING_CUSTOMER,
    beneficiaryVaultId: MLG_IOLTA_WF_BENEFICIARY_VAULT_ID,
    beneficiaryName: MLG_IOLTA_WF_BENEFICIARY_NAME,
    beneficiaryRoutingNumber: MLG_IOLTA_WF_ACH_ROUTING,
    amount: MLG_IOLTA_WF_AMOUNT,
    currency: MLG_IOLTA_WF_CURRENCY,
    reference: MLG_IOLTA_WF_REFERENCE,
    settlementSpeed: MLG_IOLTA_WF_SETTLEMENT_SPEED,
  };
  for (const [name, value] of Object.entries(expected)) {
    if (requiredString(parameters[name], name) !== value) throw new Error(`${name} must be ${value}`);
  }

  // The runbook approves an account by its last four; the full number is
  // supplied at execution and must resolve to that account.
  const beneficiaryAccountNumber = requiredString(
    parameters['beneficiaryAccountNumber'], 'beneficiaryAccountNumber',
  );
  if (!/^\d{4,17}$/.test(beneficiaryAccountNumber)) {
    throw new Error('beneficiaryAccountNumber must be 4 to 17 digits');
  }
  if (!beneficiaryAccountNumber.endsWith(MLG_IOLTA_WF_BENEFICIARY_ACCOUNT_SUFFIX)) {
    throw new Error(
      `beneficiaryAccountNumber must end with the approved suffix ${MLG_IOLTA_WF_BENEFICIARY_ACCOUNT_SUFFIX}`,
    );
  }

  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== MLG_IOLTA_WF_ACH_RUNBOOK_ID) {
    throw new Error('executionIntentObject.runbookId mismatch');
  }
  if (intent['requestedAction'] !== 'SUBMIT_MLG_IOLTA_WF_ACH') {
    throw new Error('executionIntentObject.requestedAction mismatch');
  }
  if (intent['verificationOnly'] !== false) {
    throw new Error('executionIntentObject.verificationOnly must be false');
  }

  if (parameters['clearedFundsAttested'] !== true) {
    throw new Error('clearedFundsAttested must be true: overdraft and credit-line funding are prohibited');
  }
  // Nothing in this dispatcher screens for compliance, so it is attested by the
  // operator rather than assumed here.
  if (parameters['complianceCleared'] !== true) {
    throw new Error('complianceCleared must be true and attested by the operator');
  }

  const amountNumber = Number(MLG_IOLTA_WF_AMOUNT);
  if (amountNumber.toFixed(2) !== MLG_IOLTA_WF_AMOUNT) {
    throw new Error('Amount does not round-trip exactly and cannot be transmitted');
  }

  const config = options.config ?? loadMlgIoltaWfAchConfig();
  if (config.allowedHosts.length === 0) throw new Error('MLG IOLTA Wells Fargo ACH allowed host list is empty');
  const request = options.request ?? (async (url: URL, init: RequestInit) => {
    const response = await fetch(url, init);
    return { status: response.status, body: await response.text() };
  });
  const token = resolveApiToken(config);
  const response = await request(
    new URL(config.endpointPath.replace(/^\/+/, ''), validateBaseUrl(config)),
    {
      method: 'POST',
      headers: {
        authorization: `Bearer ${token}`,
        accept: 'application/json',
        'content-type': 'application/json',
        'x-correlation-id': correlationId,
        'x-idempotency-key': correlationId,
      },
      body: JSON.stringify({
        vaultId: MLG_IOLTA_WF_SOURCE_VAULT_ID,
        beneficiaryName: MLG_IOLTA_WF_BENEFICIARY_NAME,
        beneficiaryAccountNumber,
        beneficiaryRoutingNumber: MLG_IOLTA_WF_ACH_ROUTING,
        amount: amountNumber,
        currency: MLG_IOLTA_WF_CURRENCY,
        remittanceInfo: MLG_IOLTA_WF_REFERENCE,
        settlementSpeed: MLG_IOLTA_WF_SETTLEMENT_SPEED,
      }),
      signal: AbortSignal.timeout(config.timeoutMs),
    },
  );

  // A timeout or non-2xx leaves the ACH entry in an UNKNOWN state. It is never
  // safe to retry a 7.77m debit automatically; this surfaces for bank inquiry.
  if (response.status < 200 || response.status >= 300) {
    const detail = response.body.replace(/\s+/g, ' ').trim().slice(0, 500);
    throw new Error(
      `MLG IOLTA Wells Fargo ACH submission failed with HTTP ${response.status}; outcome is UNKNOWN and requires bank inquiry`
      + (detail ? `: ${detail}` : ''),
    );
  }

  const result = parseResponse(response.body);
  if (result['success'] !== true) {
    const detail = typeof result['error'] === 'string' ? `: ${result['error']}` : '';
    throw new Error(`MLG IOLTA Wells Fargo ACH submission was not accepted${detail}`);
  }

  const paymentId = bankIssued(result['paymentId'], 'paymentId');
  const traceNumber = bankIssued(result['traceNumber'], 'traceNumber');
  const escrowId = requiredString(result['escrowId'], 'escrowId');
  const bankStatus = requiredString(result['status'], 'status');
  const operationKoreId = requiredString(result['operationKoreId'], 'operationKoreId');

  if (result['amount'] !== undefined && Number(result['amount']).toFixed(2) !== MLG_IOLTA_WF_AMOUNT) {
    throw new Error('MLG IOLTA Wells Fargo ACH echoed a different amount');
  }
  if (typeof result['beneficiaryAccount'] === 'string'
    && !result['beneficiaryAccount'].endsWith(MLG_IOLTA_WF_BENEFICIARY_ACCOUNT_SUFFIX)) {
    throw new Error('MLG IOLTA Wells Fargo ACH echoed a different beneficiary account');
  }

  return {
    status: 'SUBMITTED',
    runbookId: MLG_IOLTA_WF_ACH_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: false,
    movementExecuted: true,
    bankInstructionSent: true,
    executionStatus: 'SUBMITTED',
    sourceVaultId: MLG_IOLTA_WF_SOURCE_VAULT_ID,
    orderingCustomer: MLG_IOLTA_WF_ORDERING_CUSTOMER,
    beneficiaryName: MLG_IOLTA_WF_BENEFICIARY_NAME,
    amount: MLG_IOLTA_WF_AMOUNT,
    currency: MLG_IOLTA_WF_CURRENCY,
    settlementSpeed: MLG_IOLTA_WF_SETTLEMENT_SPEED,
    paymentId,
    traceNumber,
    escrowId,
    bankStatus,
    operationKoreId,
    creditFinal: false,
    returnWindowDays: 5,
  };
}
