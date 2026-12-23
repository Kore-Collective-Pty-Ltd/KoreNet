"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.FNB_ACCOUNT_ONBOARD_RUNBOOK_ID = void 0;
exports.dispatchFnbAccountOnboardRunbook = dispatchFnbAccountOnboardRunbook;
const node_path_1 = __importDefault(require("node:path"));
const node_child_process_1 = require("node:child_process");
exports.FNB_ACCOUNT_ONBOARD_RUNBOOK_ID = 'RB-FNB-ACCOUNT-ONBOARD-001';
const REQUESTED_ACTION = 'CREATE_VAULT_AND_ONBOARD_FNB_ACCOUNT';
const REQUIRED_STRING_PARAMS = [
    'vaultId', 'vaultName', 'ownerId', 'accountNumber', 'accountHolder', 'koreId',
    'bankName', 'swiftCode', 'currency', 'jurisdiction', 'role', 'pairingId', 'linkId',
];
const ALLOWED_ROLES = new Set(['BENEFICIARY', 'TREASURY', 'CHEQUE', 'SAVINGS', 'NOSTRO']);
function reject(reason) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: reason };
}
function dispatchFnbAccountOnboardRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.FNB_ACCOUNT_ONBOARD_RUNBOOK_ID) {
        return reject('runbookId mismatch');
    }
    const issueOwner = parameters['issueOwnerIdentity'] ?? false;
    if (typeof issueOwner !== 'boolean') {
        return reject('issueOwnerIdentity must be a boolean');
    }
    if (issueOwner && parameters['koreId'] != null) {
        return reject('koreId must not be supplied when issuing an owner identity');
    }
    for (const key of REQUIRED_STRING_PARAMS) {
        if (key === 'koreId' && issueOwner)
            continue;
        const value = parameters[key];
        if (typeof value !== 'string' || value.trim() === '') {
            return reject(`${key} is required and must be a non-empty string`);
        }
    }
    const digits = String(parameters['accountNumber']).replace(/\D/g, '');
    if (digits.length < 6 || digits.length > 17) {
        return reject('accountNumber must contain between 6 and 17 digits');
    }
    const currency = String(parameters['currency']);
    if (!/^[A-Z]{3}$/.test(currency)) {
        return reject('currency must be a three-letter uppercase ISO 4217 code');
    }
    // XXX is the marker used by the placeholder vaults imported on 2026-09-03.
    // Onboarding a real account under it would recreate that defect.
    if (currency === 'XXX') {
        return reject('currency XXX is a placeholder marker, not a real currency');
    }
    if (!/^([A-Z0-9]{8}|[A-Z0-9]{11})$/.test(String(parameters['swiftCode']))) {
        return reject('swiftCode must be 8 or 11 uppercase alphanumeric characters');
    }
    if (!ALLOWED_ROLES.has(String(parameters['role']))) {
        return reject('role is not an allowed account role');
    }
    if (parameters['vaultId'] === parameters['pairingId']
        || parameters['pairingId'] === parameters['linkId']
        || parameters['vaultId'] === parameters['linkId']) {
        return reject('vaultId, pairingId, and linkId must all differ');
    }
    const routingNumber = parameters['routingNumber'] ?? '';
    const iban = parameters['iban'] ?? '';
    if (routingNumber !== '' || iban !== '') {
        return reject('routingNumber and iban must remain empty until bank-issued values are supplied');
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return reject('executionIntentObject required');
    }
    const object = intent;
    if (object['runbookId'] !== runbookId
        || object['requestedAction'] !== REQUESTED_ACTION
        || object['verificationOnly'] !== false) {
        return reject('executionIntentObject mismatch');
    }
    const scriptPath = node_path_1.default.join(process.env['REPO_ROOT'] ?? process.cwd(), 'Scripts', 'rb_fnb_account_onboard_001.py');
    const processResult = (0, node_child_process_1.spawnSync)('python', [scriptPath], {
        encoding: 'utf8',
        timeout: 120_000,
        env: {
            ...process.env,
            KORENET_RUNBOOK_ID: runbookId,
            KORENET_CORRELATION_ID: correlationId,
            KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
            KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
        },
    });
    const output = String(processResult.stdout ?? '');
    let status = processResult.status === 0 ? 'COMPLETED' : 'FAILED';
    if (processResult.status === 0 && output.includes('"status":"DRY_RUN"'))
        status = 'DRY_RUN';
    return {
        status,
        exitCode: processResult.status,
        stdoutTail: output.slice(-8000),
        stderrTail: String(processResult.stderr ?? processResult.error?.message ?? '').slice(-3000),
    };
}
//# sourceMappingURL=fnbAccountOnboardRunbook.js.map