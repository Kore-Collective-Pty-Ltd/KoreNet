"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.PLATFORM_ROLLOUT_RUNBOOK_ID = void 0;
exports.dispatchPlatformRolloutRunbook = dispatchPlatformRolloutRunbook;
const node_child_process_1 = require("node:child_process");
exports.PLATFORM_ROLLOUT_RUNBOOK_ID = 'RB-PLATFORM-ROLLOUT-001';
const PLATFORM_IMAGE = /^korenetsacr\.azurecr\.io\/platform\/korenet-platform@sha256:[a-f0-9]{64}$/;
const WATCHDOG_IMAGE = /^korenetsacr\.azurecr\.io\/watchdog@sha256:[a-f0-9]{64}$/;
function fail(message) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}
function dispatchPlatformRolloutRunbook(correlationId, runbookId, parameters) {
    if (runbookId !== exports.PLATFORM_ROLLOUT_RUNBOOK_ID)
        return fail('runbookId mismatch');
    if (typeof parameters['platformImage'] !== 'string' || !PLATFORM_IMAGE.test(parameters['platformImage'])) {
        return fail('platformImage must be an immutable korenetsacr.azurecr.io/platform/korenet-platform digest');
    }
    if (typeof parameters['watchdogImage'] !== 'string' || !WATCHDOG_IMAGE.test(parameters['watchdogImage'])) {
        return fail('watchdogImage must be an immutable korenetsacr.azurecr.io/watchdog digest');
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent))
        return fail('executionIntentObject is required');
    const intentObject = intent;
    if (intentObject['runbookId'] !== exports.PLATFORM_ROLLOUT_RUNBOOK_ID)
        return fail('executionIntentObject.runbookId mismatch');
    if (intentObject['requestedAction'] !== 'COMPLETE_CONTROL_PLANES') {
        return fail('executionIntentObject.requestedAction must be COMPLETE_CONTROL_PLANES');
    }
    if (intentObject['verificationOnly'] !== false)
        return fail('executionIntentObject.verificationOnly must be false');
    const proc = (0, node_child_process_1.spawnSync)('python3', ['Scripts/rb_control_planes_rollout_001.py'], {
        cwd: process.env['REPO_ROOT'] ?? process.cwd(),
        encoding: 'utf8',
        timeout: 900_000,
        env: {
            ...process.env,
            KORENET_RUNBOOK_ID: runbookId,
            KORENET_CORRELATION_ID: correlationId,
            KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
        },
    });
    return {
        status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
        exitCode: proc.status,
        stdoutTail: String(proc.stdout ?? '').slice(-8000),
        stderrTail: String(proc.stderr ?? proc.error?.message ?? '').slice(-5000),
    };
}
//# sourceMappingURL=platformRolloutRunbook.js.map