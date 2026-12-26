"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID = void 0;
exports.dispatchGenesisFinalizationExecuteRunbook = dispatchGenesisFinalizationExecuteRunbook;
exports.GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID = 'RB-GENESIS-FINALIZATION-EXECUTE-001';
const BASE_URL = 'http://korenet-korenet-api.default.svc.cluster.local:8080/api/genesis/finalization';
const STATUS_URL = `${BASE_URL}/status`;
const EXECUTE_URL = `${BASE_URL}/execute`;
const EXECUTE_PARTIAL_URL = `${BASE_URL}/execute/partial`;
const REQUESTED_ACTION = 'EXECUTE_GENESIS_FINALIZATION';
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SUCCESS_STATUS = 'CompletedSuccess';
const EXECUTE_TIMEOUT_MS = 600_000;
const STATUS_TIMEOUT_MS = 20_000;
function fail(message, exitCode = 2) {
    return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}
async function fetchJson(url, init, timeoutMs) {
    const response = await fetch(url, { ...init, signal: AbortSignal.timeout(timeoutMs) });
    const body = await response.text();
    return { ok: response.ok, status: response.status, body };
}
async function dispatchGenesisFinalizationExecuteRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID)
        return fail('runbookId mismatch');
    const unexpected = Object.keys(parameters).filter((key) => key !== 'execute' && key !== 'executionIntentObject' && key !== 'tenantId' && key !== 'sections');
    if (unexpected.length > 0)
        return fail(`unexpected parameters: ${unexpected.join(',')}`);
    const tenantId = typeof parameters['tenantId'] === 'string' ? parameters['tenantId'].trim() : '';
    if (!UUID.test(tenantId))
        return fail('tenantId must be an approval-bound UUID');
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return fail('executionIntentObject is required');
    }
    const intentObject = intent;
    if (intentObject['runbookId'] !== runbookId ||
        intentObject['requestedAction'] !== REQUESTED_ACTION ||
        intentObject['verificationOnly'] !== false ||
        intentObject['movesMoney'] !== false) {
        return fail('executionIntentObject mismatch');
    }
    let sections;
    const rawSections = parameters['sections'];
    if (rawSections !== undefined) {
        if (!Array.isArray(rawSections) ||
            rawSections.length === 0 ||
            rawSections.some((entry) => !Number.isInteger(entry) || entry < 1 || entry > 18)) {
            return fail('sections must be a non-empty array of integers 1-18');
        }
        sections = rawSections;
    }
    let statusBefore = null;
    try {
        const before = await fetchJson(STATUS_URL, { method: 'GET' }, STATUS_TIMEOUT_MS);
        if (before.status === 200) {
            statusBefore = JSON.parse(before.body);
        }
        else if (before.status !== 404) {
            return fail(`status probe failed: HTTP ${before.status} ${before.body.slice(-500)}`, 1);
        }
    }
    catch (error) {
        return fail(`status probe failed: ${String(error)}`, 1);
    }
    const plan = {
        runbookId,
        correlationId,
        tenantId,
        sections: sections ?? 'all',
        endpoint: sections ? EXECUTE_PARTIAL_URL : EXECUTE_URL,
        latestRunBefore: statusBefore,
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
    const url = new URL(sections ? EXECUTE_PARTIAL_URL : EXECUTE_URL);
    url.searchParams.set('tenantId', tenantId);
    url.searchParams.set('correlationId', correlationId);
    let executeResponse;
    try {
        executeResponse = await fetchJson(url.toString(), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: sections ? JSON.stringify(sections) : undefined,
        }, EXECUTE_TIMEOUT_MS);
    }
    catch (error) {
        return fail(`execute call failed: ${String(error)}`, 1);
    }
    if (!executeResponse.ok) {
        return fail(`execute call failed: HTTP ${executeResponse.status} ${executeResponse.body.slice(-2000)}`, 1);
    }
    let run;
    try {
        run = JSON.parse(executeResponse.body);
    }
    catch (error) {
        return fail(`execute response invalid JSON: ${String(error)}`, 1);
    }
    const succeeded = run.status === SUCCESS_STATUS &&
        typeof run.totalSections === 'number' &&
        run.completedSections === run.totalSections &&
        (run.failedSections ?? 0) === 0;
    if (!succeeded) {
        return fail(`genesis run did not complete successfully: ${JSON.stringify(run)}`, 1);
    }
    return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify({ ...plan, run }),
        stderrTail: '',
    };
}
//# sourceMappingURL=genesisFinalizationExecuteRunbook.js.map