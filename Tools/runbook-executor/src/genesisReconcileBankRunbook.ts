import { createHmac } from 'node:crypto';

export const GENESIS_RECONCILE_BANK_RUNBOOK_ID = 'RB-GENESIS-RECONCILE-BANK-001';

export type GenesisReconcileBankResult = {
  status: string;
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

const BASE_URL = (process.env.GENESIS_RECONCILE_BASE_URL ?? 'http://genesis-reconcile.korenet.svc.cluster.local:80/api/genesis/reconcile').replace(/\/+$/, '');
const HEALTH_URL = `${BASE_URL}/health`;
const WEBHOOK_URL = `${BASE_URL}/webhook`;
const REQUESTED_ACTION = 'PLAN_GENESIS_RECONCILE_FOR_BANK';

// Wire values for Common.Fabric.Genesis.Reconcile enums. The service deserializes with
// JsonStringEnumConverter(allowIntegerValues: true), so the ordinal is the only encoding
// guaranteed to bind regardless of the camelCase naming policy. genesisReconcileBankRunbook.test.ts
// pins these ordinals against the C# declarations.
const MODE_DRY_RUN = 0;
const TARGET_SCOPE_BANK = 1;

const EXPECTED_DRY_RUN_PHASE = 'DRY_RUN_REPORT';
const BANK_CODE = /^[A-Z][A-Z0-9_]{2,39}$/;
// Scope-like tokens are refused even though targetScope.type is pinned to BANK.
const RESERVED_BANK_CODES = new Set(['ALL', 'ANY', 'EVERY', 'WILDCARD', 'DEFAULT']);
const CURRENCY = /^[A-Z]{3}$/;
const ENVIRONMENTS = new Set(['prod', 'staging', 'dev']);
const ALLOWED_PARAMS = new Set([
  'bankCode',
  'environment',
  'minAmount',
  'currencyFilter',
  'maxBatchSize',
  'execute',
  'executionIntentObject',
]);
const WEBHOOK_TIMEOUT_MS = 300_000;
const HEALTH_TIMEOUT_MS = 20_000;

function fail(message: string, exitCode = 2): GenesisReconcileBankResult {
  return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}

type WebhookResponse = {
  success?: boolean;
  run_id?: string;
  phase?: string;
  mode?: string;
  audit_path?: string;
  ack_required?: boolean;
};

async function fetchJson(
  url: string,
  init: RequestInit,
  timeoutMs: number,
): Promise<{ ok: boolean; status: number; body: string }> {
  const response = await fetch(url, { ...init, signal: AbortSignal.timeout(timeoutMs) });
  const body = await response.text();
  return { ok: response.ok, status: response.status, body };
}

export async function dispatchGenesisReconcileBankRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): Promise<GenesisReconcileBankResult> {
  if (runbookId !== GENESIS_RECONCILE_BANK_RUNBOOK_ID) return fail('runbookId mismatch');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return fail('confirmation phrase mismatch');
  if (parameters['execute'] !== undefined && typeof parameters['execute'] !== 'boolean') {
    return fail('execute must be a boolean');
  }

  const unexpected = Object.keys(parameters).filter((key) => !ALLOWED_PARAMS.has(key));
  if (unexpected.length > 0) return fail(`unexpected parameters: ${unexpected.join(',')}`);

  const bankCode = typeof parameters['bankCode'] === 'string' ? parameters['bankCode'].trim() : '';
  if (!BANK_CODE.test(bankCode) || RESERVED_BANK_CODES.has(bankCode)) {
    return fail('bankCode must be an approval-bound uppercase bank identifier');
  }

  const environment =
    parameters['environment'] === undefined ? 'prod' : String(parameters['environment']);
  if (!ENVIRONMENTS.has(environment)) {
    return fail(`environment must be one of ${[...ENVIRONMENTS].join(',')}`);
  }

  let minAmount = 0;
  if (parameters['minAmount'] !== undefined) {
    if (typeof parameters['minAmount'] !== 'number' || !Number.isFinite(parameters['minAmount']) || parameters['minAmount'] < 0) {
      return fail('minAmount must be a non-negative number');
    }
    minAmount = parameters['minAmount'];
  }

  let currencyFilter: string[] | undefined;
  if (parameters['currencyFilter'] !== undefined) {
    const raw = parameters['currencyFilter'];
    if (!Array.isArray(raw) || raw.length === 0 || raw.some((entry) => typeof entry !== 'string' || !CURRENCY.test(entry))) {
      return fail('currencyFilter must be a non-empty array of ISO 4217 alpha-3 codes');
    }
    currencyFilter = raw as string[];
  }

  let maxBatchSize = 250;
  if (parameters['maxBatchSize'] !== undefined) {
    const raw = parameters['maxBatchSize'];
    if (!Number.isInteger(raw) || (raw as number) < 1 || (raw as number) > 250) {
      return fail('maxBatchSize must be an integer 1-250');
    }
    maxBatchSize = raw as number;
  }

  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return fail('executionIntentObject is required');
  }
  const intentObject = intent as Record<string, unknown>;
  if (
    intentObject['runbookId'] !== runbookId ||
    intentObject['requestedAction'] !== REQUESTED_ACTION ||
    intentObject['verificationOnly'] !== true ||
    intentObject['movesMoney'] !== false
  ) {
    return fail('executionIntentObject mismatch');
  }

  let health: { ok: boolean; status: number; body: string };
  try {
    health = await fetchJson(HEALTH_URL, { method: 'GET' }, HEALTH_TIMEOUT_MS);
  } catch (error) {
    return fail(`health probe failed: ${String(error)}`, 1);
  }
  if (!health.ok) {
    return fail(`health probe failed: HTTP ${health.status} ${health.body.slice(-500)}`, 1);
  }

  const request = {
    environment,
    targetScope: { type: TARGET_SCOPE_BANK, bankCode },
    minAmount,
    currencyFilter,
    mode: MODE_DRY_RUN,
    requireHumanAck: true,
    notifyOps: true,
    maxBatchSize,
    correlationId,
  };

  const plan = {
    runbookId,
    correlationId,
    endpoint: WEBHOOK_URL,
    scope: `BANK:${bankCode}`,
    mode: 'DRY_RUN',
    request,
  };

  if (parameters['execute'] !== true) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({
        planOnly: true,
        ...plan,
        note: 'Execute with execute=true and a fresh approval envelope to request the DRY_RUN plan from the service.',
      }),
      stderrTail: '',
    };
  }

  const webhookBody = JSON.stringify({
    webhookId: correlationId,
    timestamp: new Date().toISOString(),
    request,
  });
  // X-Webhook-Signature: sha256=<hex HMAC-SHA256 of raw body> — the format
  // HmacWebhookSignatureValidator expects. Unsigned calls 401 once
  // GENESIS_WEBHOOK_SECRET is set on the service; this pod reads the same
  // key from korenet-secrets.
  const webhookSecret = (process.env.GENESIS_WEBHOOK_SECRET ?? '').trim();
  const webhookHeaders: Record<string, string> = { 'Content-Type': 'application/json' };
  if (webhookSecret) {
    webhookHeaders['X-Webhook-Signature'] =
      `sha256=${createHmac('sha256', webhookSecret).update(webhookBody, 'utf8').digest('hex')}`;
  }

  let webhookResponse: { ok: boolean; status: number; body: string };
  try {
    webhookResponse = await fetchJson(
      WEBHOOK_URL,
      {
        method: 'POST',
        headers: webhookHeaders,
        body: webhookBody,
      },
      WEBHOOK_TIMEOUT_MS,
    );
  } catch (error) {
    return fail(`reconcile webhook call failed: ${String(error)}`, 1);
  }

  if (!webhookResponse.ok) {
    return fail(
      `reconcile webhook call failed: HTTP ${webhookResponse.status} ${webhookResponse.body.slice(-2000)}`,
      1,
    );
  }

  let response: WebhookResponse;
  try {
    const parsed: unknown = JSON.parse(webhookResponse.body);
    if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return fail('reconcile webhook response must be an object', 1);
    }
    response = parsed as WebhookResponse;
  } catch (error) {
    return fail(`reconcile webhook response invalid JSON: ${String(error)}`, 1);
  }

  // A non-DRY_RUN phase means the service applied a different mode than the one requested.
  if (response.success !== true || response.phase !== EXPECTED_DRY_RUN_PHASE) {
    return fail(
      `reconcile did not return a ${EXPECTED_DRY_RUN_PHASE}: ${JSON.stringify(response)}`,
      1,
    );
  }

  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: JSON.stringify({ ...plan, response }),
    stderrTail: '',
  };
}
