"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.dispatchOmegaFinalProductionLiveRunbook = dispatchOmegaFinalProductionLiveRunbook;
const omegaFinalProductionLiveRunbookHandler_1 = require("./omegaFinalProductionLiveRunbookHandler");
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
function dispatchOmegaFinalProductionLiveRunbook(options) {
    const { parameters, correlationId } = options;
    const allowedParameters = new Set([
        'executionIntentObject',
        'documentEvidence',
        'terminalEvidence',
        'phaseEvidence',
    ]);
    const unexpectedParameters = Object.keys(parameters).filter((key) => !allowedParameters.has(key));
    if (unexpectedParameters.length > 0) {
        throw new Error(`Unsupported parameters for verification-only runbook: ${unexpectedParameters.join(', ')}`);
    }
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== omegaFinalProductionLiveRunbookHandler_1.OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID) {
        throw new Error(`executionIntentObject.runbookId must be ${omegaFinalProductionLiveRunbookHandler_1.OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID}`);
    }
    if (intent['requestedAction'] !== 'EXECUTE_OMEGAFINAL_PRODUCTION_CONTROL_REGISTER') {
        throw new Error('executionIntentObject.requestedAction must be EXECUTE_OMEGAFINAL_PRODUCTION_CONTROL_REGISTER');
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
    const digestRecord = (name) => {
        const value = parameters[name];
        if (value === undefined)
            return undefined;
        const record = requiredObject(value, name);
        for (const [key, digest] of Object.entries(record)) {
            if (typeof digest !== 'string' || !/^[a-fA-F0-9]{64}$/.test(digest.trim())) {
                throw new Error(`${name}.${key} must be a 64-character hexadecimal SHA-256 digest`);
            }
            record[key] = digest.trim().toLowerCase();
        }
        return record;
    };
    return (0, omegaFinalProductionLiveRunbookHandler_1.verifyOmegaFinalProductionLiveDocument)({
        documentEvidence,
        correlationId,
        terminalEvidence: digestRecord('terminalEvidence'),
        phaseEvidence: digestRecord('phaseEvidence'),
    });
}
//# sourceMappingURL=omegaFinalProductionLiveRunbookController.js.map