"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS = exports.EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS = exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID = void 0;
exports.validateEmergencyPayrunFinalParameters = validateEmergencyPayrunFinalParameters;
exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID = 'RB-EMERGENCY-PAYRUN-FINAL-001';
exports.EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS = [
    'trialRun',
    'topologyHydrationEvidence',
    'pathwaysClear',
    'cardsVault',
    'vaultMasterSynced',
    'vaultPairingsResolved',
    'bopCode',
    'purposeCode',
    'emp201Prn',
    'employmentContractRegistrationEvidence',
];
exports.EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS = [
    'employeeIds',
    'paymentRoute',
    'payrollTemplatePath',
    'currency',
    'execute',
];
function isRecord(value) {
    return typeof value === 'object' && value !== null && !Array.isArray(value);
}
function isEvidenceReceipt(value) {
    return typeof value === 'string' && value.trim().length > 0;
}
function isNonEmptyString(value) {
    return typeof value === 'string' && value.trim().length > 0;
}
function validateEmergencyPayrunFinalParameters(parameters) {
    const allowed = new Set([
        ...exports.EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS,
        ...exports.EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS,
    ]);
    const missing = exports.EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS.filter((name) => !Object.prototype.hasOwnProperty.call(parameters, name));
    const unknown = Object.keys(parameters).filter((name) => !allowed.has(name));
    if (missing.length > 0) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} missing required parameters: ${missing.join(', ')}`);
    }
    if (unknown.length > 0) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} rejected unknown parameters: ${unknown.join(', ')}`);
    }
    if (parameters.trialRun !== true) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires trialRun=true`);
    }
    if (parameters.execute === true) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} refuses execute=true`);
    }
    if (!isEvidenceReceipt(parameters.topologyHydrationEvidence)) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires non-empty topologyHydrationEvidence`);
    }
    if (typeof parameters.pathwaysClear !== 'boolean') {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires boolean pathwaysClear`);
    }
    if (!isRecord(parameters.cardsVault)) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires cardsVault object`);
    }
    const vaultId = parameters.cardsVault.vault_id;
    const accountRef = parameters.cardsVault.account_ref;
    if (!isNonEmptyString(vaultId) && !isNonEmptyString(accountRef)) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires cardsVault.vault_id or cardsVault.account_ref`);
    }
    if (typeof parameters.vaultMasterSynced !== 'boolean') {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires boolean vaultMasterSynced`);
    }
    if (typeof parameters.vaultPairingsResolved !== 'boolean') {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires boolean vaultPairingsResolved`);
    }
    for (const name of ['bopCode', 'purposeCode', 'emp201Prn']) {
        if (!isNonEmptyString(parameters[name])) {
            throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires non-empty ${name}`);
        }
    }
    if (!isEvidenceReceipt(parameters.employmentContractRegistrationEvidence)) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires non-empty employmentContractRegistrationEvidence`);
    }
    if (parameters.employeeIds !== undefined) {
        if (!Array.isArray(parameters.employeeIds) ||
            parameters.employeeIds.length !== 1 ||
            parameters.employeeIds[0] !== 'EMP-001') {
            throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} employeeIds must equal ["EMP-001"]`);
        }
    }
    if (parameters.paymentRoute !== undefined) {
        const route = String(parameters.paymentRoute).trim().toUpperCase();
        if (!['CHOICE_REQUIRED', 'KOREID', 'ACCOUNT'].includes(route)) {
            throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} paymentRoute must be CHOICE_REQUIRED, KOREID, or ACCOUNT`);
        }
    }
    if (parameters.payrollTemplatePath !== undefined && !isNonEmptyString(parameters.payrollTemplatePath)) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} payrollTemplatePath must be a non-empty string`);
    }
    if (parameters.currency !== undefined &&
        (typeof parameters.currency !== 'string' || !/^[A-Za-z]{3}$/.test(parameters.currency.trim()))) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} currency must be a three-letter code`);
    }
    if (parameters.execute !== undefined && parameters.execute !== false) {
        throw new Error(`[SECURITY] ${exports.EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} execute must be false`);
    }
}
//# sourceMappingURL=emergencyPayrunFinalContract.js.map