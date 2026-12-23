"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID = void 0;
exports.dispatchBankPairingNostroClassifyRunbook = dispatchBankPairingNostroClassifyRunbook;
const node_path_1 = __importDefault(require("node:path"));
const node_child_process_1 = require("node:child_process");
exports.BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID = 'RB-BANK-PAIRING-NOSTRO-CLASSIFY-001';
const REQUESTED_ACTION = 'CLASSIFY_UNTYPED_NOSTRO_BANK_PAIRINGS';
function reject(reason) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: reason };
}
function dispatchBankPairingNostroClassifyRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID) {
        return reject('runbookId mismatch');
    }
    // The approver pins the eligible-row count, so an approval cannot silently
    // apply to a larger set than was reviewed.
    const expected = parameters['expectedRowCount'];
    if (typeof expected !== 'number' || !Number.isInteger(expected) || expected < 1) {
        return reject('expectedRowCount must be a positive integer');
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
    const scriptPath = node_path_1.default.join(process.env['REPO_ROOT'] ?? process.cwd(), 'Scripts', 'rb_bank_pairing_nostro_classify_001.py');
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
//# sourceMappingURL=bankPairingNostroClassifyRunbook.js.map