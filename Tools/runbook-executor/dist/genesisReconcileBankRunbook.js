"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.GENESIS_RECONCILE_BANK_RUNBOOK_ID = void 0;
exports.dispatchGenesisReconcileBankRunbook = dispatchGenesisReconcileBankRunbook;
exports.GENESIS_RECONCILE_BANK_RUNBOOK_ID = 'RB-GENESIS-RECONCILE-BANK-001';
const BASE_URL = 'http://genesis-reconcile.default.svc.cluster.local:80/api/genesis/reconcile';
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
function fail(message, exitCode = 2) {
    return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}
async function fetchJson(url, init, timeoutMs) {
    const response = await fetch(url, { ...init, signal: AbortSignal.timeout(timeoutMs) });
    const body = await response.text();
    return { ok: response.ok, status: response.status, body };
}
async function dispatchGenesisReconcileBankRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.GENESIS_RECONCILE_BANK_RUNBOOK_ID)
        return fail('runbookId mismatch');
    if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return fail('confirmation phrase mismatch');
    if (parameters['execute'] !== undefined && typeof parameters['execute'] !== 'boolean') {
        return fail('execute must be a boolean');
    }
    const unexpected = Object.keys(parameters).filter((key) => !ALLOWED_PARAMS.has(key));
    if (unexpected.length > 0)
        return fail(`unexpected parameters: ${unexpected.join(',')}`);
    const bankCode = typeof parameters['bankCode'] === 'string' ? parameters['bankCode'].trim() : '';
    if (!BANK_CODE.test(bankCode) || RESERVED_BANK_CODES.has(bankCode)) {
        return fail('bankCode must be an approval-bound uppercase bank identifier');
    }
    const environment = parameters['environment'] === undefined ? 'prod' : String(parameters['environment']);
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
    let currencyFilter;
    if (parameters['currencyFilter'] !== undefined) {
        const raw = parameters['currencyFilter'];
        if (!Array.isArray(raw) || raw.length === 0 || raw.some((entry) => typeof entry !== 'string' || !CURRENCY.test(entry))) {
            return fail('currencyFilter must be a non-empty array of ISO 4217 alpha-3 codes');
        }
        currencyFilter = raw;
    }
    let maxBatchSize = 250;
    if (parameters['maxBatchSize'] !== undefined) {
        const raw = parameters['maxBatchSize'];
        if (!Number.isInteger(raw) || raw < 1 || raw > 250) {
            return fail('maxBatchSize must be an integer 1-250');
        }
        maxBatchSize = raw;
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return fail('executionIntentObject is required');
    }
    const intentObject = intent;
    if (intentObject['runbookId'] !== runbookId ||
        intentObject['requestedAction'] !== REQUESTED_ACTION ||
        intentObject['verificationOnly'] !== true ||
        intentObject['movesMoney'] !== false) {
        return fail('executionIntentObject mismatch');
    }
    let health;
    try {
        health = await fetchJson(HEALTH_URL, { method: 'GET' }, HEALTH_TIMEOUT_MS);
    }
    catch (error) {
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
    let webhookResponse;
    try {
        webhookResponse = await fetchJson(WEBHOOK_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                webhookId: correlationId,
                timestamp: new Date().toISOString(),
                request,
            }),
        }, WEBHOOK_TIMEOUT_MS);
    }
    catch (error) {
        return fail(`reconcile webhook call failed: ${String(error)}`, 1);
    }
    if (!webhookResponse.ok) {
        return fail(`reconcile webhook call failed: HTTP ${webhookResponse.status} ${webhookResponse.body.slice(-2000)}`, 1);
    }
    let response;
    try {
        const parsed = JSON.parse(webhookResponse.body);
        if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
            return fail('reconcile webhook response must be an object', 1);
        }
        response = parsed;
    }
    catch (error) {
        return fail(`reconcile webhook response invalid JSON: ${String(error)}`, 1);
    }
    // A non-DRY_RUN phase means the service applied a different mode than the one requested.
    if (response.success !== true || response.phase !== EXPECTED_DRY_RUN_PHASE) {
        return fail(`reconcile did not return a ${EXPECTED_DRY_RUN_PHASE}: ${JSON.stringify(response)}`, 1);
    }
    return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify({ ...plan, response }),
        stderrTail: '',
    };
}
//# sourceMappingURL=genesisReconcileBankRunbook.js.map