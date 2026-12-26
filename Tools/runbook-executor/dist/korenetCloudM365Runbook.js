"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.KORENET_CLOUD_M365_RUNBOOK_ID = void 0;
exports.dispatchKoreNetCloudM365Runbook = dispatchKoreNetCloudM365Runbook;
const node_child_process_1 = require("node:child_process");
exports.KORENET_CLOUD_M365_RUNBOOK_ID = 'RB-KORENET-CLOUD-M365-SIGNIN-001';
const VIP_IMAGE = /^korenetsacr\.azurecr\.io\/vip-portal-frontend@sha256:[a-f0-9]{64}$/;
const SHA256 = /^[a-f0-9]{64}$/;
function fail(message) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}
function dispatchKoreNetCloudM365Runbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.KORENET_CLOUD_M365_RUNBOOK_ID)
        return fail('runbookId mismatch');
    if (typeof parameters['vipImage'] !== 'string' || !VIP_IMAGE.test(parameters['vipImage'])) {
        return fail('vipImage must be an immutable vip-portal-frontend ACR digest');
    }
    if (typeof parameters['ingressManifestSha256'] !== 'string'
        || !SHA256.test(parameters['ingressManifestSha256'])) {
        return fail('ingressManifestSha256 must be a lowercase SHA-256 digest');
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return fail('executionIntentObject is required');
    }
    const intentObject = intent;
    if (intentObject['runbookId'] !== exports.KORENET_CLOUD_M365_RUNBOOK_ID) {
        return fail('executionIntentObject.runbookId mismatch');
    }
    if (intentObject['requestedAction'] !== 'ISOLATE_VIP_PORTAL_ON_KORENET_CLOUD_M365') {
        return fail('executionIntentObject.requestedAction mismatch');
    }
    if (intentObject['verificationOnly'] !== false) {
        return fail('executionIntentObject.verificationOnly must be false');
    }
    const proc = (0, node_child_process_1.spawnSync)('python3', ['Scripts/rb_korenet_cloud_m365_signin_001.py'], {
        cwd: process.env['REPO_ROOT'] ?? process.cwd(),
        encoding: 'utf8',
        timeout: 900_000,
        env: {
            ...process.env,
            KORENET_RUNBOOK_ID: runbookId,
            KORENET_CORRELATION_ID: correlationId,
            KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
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
//# sourceMappingURL=korenetCloudM365Runbook.js.map