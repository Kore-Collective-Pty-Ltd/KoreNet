"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID = void 0;
exports.dispatchAllAccountUnificationOrchestratorRunbook = dispatchAllAccountUnificationOrchestratorRunbook;
const node_path_1 = __importDefault(require("node:path"));
const node_child_process_1 = require("node:child_process");
exports.ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID = 'RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001';
async function dispatchAllAccountUnificationOrchestratorRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID) {
        return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'runbookId mismatch' };
    }
    const apiBaseUrl = 'http://korenet-api.default.svc.cluster.local';
    if (parameters['apiBaseUrl'] !== apiBaseUrl) {
        return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'apiBaseUrl mismatch' };
    }
    const timeoutSeconds = parameters['timeoutSeconds'];
    if (!Number.isInteger(timeoutSeconds) || timeoutSeconds < 300 || timeoutSeconds > 1800) {
        return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'timeoutSeconds must be an integer from 300 through 1800' };
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject required' };
    }
    const object = intent;
    if (object['runbookId'] !== runbookId
        || object['requestedAction'] !== 'RUN_ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR'
        || object['verificationOnly'] !== false) {
        return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject mismatch' };
    }
    const scriptPath = node_path_1.default.join(process.env['REPO_ROOT'] ?? process.cwd(), 'Scripts', 'rb_all_account_unification_orchestrator_001.py');
    const processResult = await new Promise((resolve) => {
        const child = (0, node_child_process_1.spawn)('python', [scriptPath], {
            timeout: (timeoutSeconds + 30) * 1000,
            env: {
                ...process.env,
                KORENET_RUNBOOK_ID: runbookId,
                KORENET_CORRELATION_ID: correlationId,
                KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
                KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
            },
        });
        let stdout = '';
        let stderr = '';
        child.stdout.on('data', (chunk) => {
            stdout = (stdout + chunk.toString('utf8')).slice(-8000);
        });
        child.stderr.on('data', (chunk) => {
            stderr = (stderr + chunk.toString('utf8')).slice(-3000);
        });
        child.on('error', (error) => {
            stderr = (stderr + error.message).slice(-3000);
        });
        child.on('close', (exitCode) => resolve({ exitCode, stdout, stderr }));
    });
    const output = processResult.stdout;
    let status = processResult.exitCode === 0 ? 'COMPLETED' : 'FAILED';
    if (processResult.exitCode === 0 && output.includes('"status": "DRY_RUN"'))
        status = 'DRY_RUN';
    return {
        status,
        exitCode: processResult.exitCode,
        stdoutTail: output,
        stderrTail: processResult.stderr,
    };
}
//# sourceMappingURL=allAccountUnificationOrchestratorRunbook.js.map