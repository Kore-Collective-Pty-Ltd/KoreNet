"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.dispatchBryanFinalLaunchRunbook = dispatchBryanFinalLaunchRunbook;
const bryanFinalLaunchRunbookHandler_1 = require("./bryanFinalLaunchRunbookHandler");
function requiredObject(value, name) {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
        throw new Error(`Missing required parameter object: ${name}`);
    }
    return value;
}
function requiredString(value, name) {
    if (typeof value !== 'string' || value.trim().length === 0) {
        throw new Error(`Missing required parameter: ${name}`);
    }
    return value.trim();
}
function dispatchBryanFinalLaunchRunbook(options) {
    const { parameters, correlationId } = options;
    const unexpectedParameters = Object.keys(parameters).filter((key) => key !== 'executionIntentObject' && key !== 'documentEvidence');
    if (unexpectedParameters.length > 0) {
        throw new Error(`Unsupported parameters for verification-only runbook: ${unexpectedParameters.join(', ')}`);
    }
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== bryanFinalLaunchRunbookHandler_1.BRYAN_FINAL_LAUNCH_RUNBOOK_ID) {
        throw new Error(`executionIntentObject.runbookId must be ${bryanFinalLaunchRunbookHandler_1.BRYAN_FINAL_LAUNCH_RUNBOOK_ID}`);
    }
    if (intent['requestedAction'] !== 'EXECUTE_COMPLETE_LAUNCH_CONTROL_REGISTER') {
        throw new Error('executionIntentObject.requestedAction must be EXECUTE_COMPLETE_LAUNCH_CONTROL_REGISTER');
    }
    if (intent['verificationOnly'] !== true) {
        throw new Error('executionIntentObject.verificationOnly must be true');
    }
    const evidence = requiredObject(parameters['documentEvidence'], 'documentEvidence');
    const sizeBytes = evidence['sizeBytes'];
    if (typeof sizeBytes !== 'number' || !Number.isSafeInteger(sizeBytes) || sizeBytes <= 0) {
        throw new Error('documentEvidence.sizeBytes must be a positive safe integer');
    }
    const documentEvidence = {
        fileName: requiredString(evidence['fileName'], 'documentEvidence.fileName'),
        sha256: requiredString(evidence['sha256'], 'documentEvidence.sha256'),
        sizeBytes,
        lastModifiedUtc: requiredString(evidence['lastModifiedUtc'], 'documentEvidence.lastModifiedUtc'),
    };
    return (0, bryanFinalLaunchRunbookHandler_1.verifyBryanFinalLaunchDocument)({ documentEvidence, correlationId });
}
//# sourceMappingURL=bryanFinalLaunchRunbookController.js.map