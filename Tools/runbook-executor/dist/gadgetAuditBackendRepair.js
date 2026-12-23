"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.PRIME_SQL_DIAGNOSTICS_SCRIPT = exports.PRIME_SQL_DIAGNOSTICS_ID = exports.GADGET_BACKEND_REPAIR_SCRIPT = exports.GADGET_BACKEND_REPAIR_ID = void 0;
exports.gadgetAuditBackendRepairRegistration = gadgetAuditBackendRepairRegistration;
exports.dispatchGadgetAuditBackendRepair = dispatchGadgetAuditBackendRepair;
exports.primeSqlDiagnosticsRegistration = primeSqlDiagnosticsRegistration;
exports.dispatchPrimeSqlDiagnostics = dispatchPrimeSqlDiagnostics;
const node_crypto_1 = require("node:crypto");
const node_path_1 = require("node:path");
const asyncProcess_1 = require("./asyncProcess");
exports.GADGET_BACKEND_REPAIR_ID = 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001';
exports.GADGET_BACKEND_REPAIR_SCRIPT = 'Scripts/rb_gadget_audit_backends_repair_001.py';
function gadgetAuditBackendRepairRegistration(env = process.env) {
    return {
        runbookId: exports.GADGET_BACKEND_REPAIR_ID,
        title: 'Fixed-target audit backend readiness and scoped audit sender repair',
        registered: true,
        disabledForExecution: env['RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR'] !== 'true',
        eligibleOnlyAfterArming: true,
        executionIntentRequired: true,
        executable: true,
        executionPath: 'python-script',
        scriptPath: exports.GADGET_BACKEND_REPAIR_SCRIPT,
        specPath: `config/runbooks/${exports.GADGET_BACKEND_REPAIR_ID}.yaml`,
        requiredParams: ['primeImage', 'omegaImage', 'primeRollbackImage', 'omegaRollbackImage',
            'expectedPrimeUid', 'expectedOmegaUid', 'expectedPrimeSpecSha256',
            'expectedOmegaSpecSha256', 'artifactsSha256', 'allowAuditSenderGrant', 'executionIntentObject'],
        optionalParams: ['execute'],
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.GADGET_BACKEND_REPAIR_ID}`,
        movesMoney: false,
        setsCustomerVisible: false,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        autoRollbackOnFailure: true,
        risk: 'HIGH',
        registrationStatus: 'ACTIVE',
        implementationStatus: 'READY',
        note: 'Default-disabled. Exact backend baselines and artifacts; current authority, expiry and PNR rechecked before every mutation. Scoped audit sender grants require signed consent. No Gadget ingress changes.',
    };
}
function dispatchGadgetAuditBackendRepair(root, correlationId, confirmationPhrase, parameters, approval, publicKeyPem) {
    return dispatchVerifiedRepair(root, correlationId, confirmationPhrase, parameters, approval, publicKeyPem, exports.GADGET_BACKEND_REPAIR_ID, exports.GADGET_BACKEND_REPAIR_SCRIPT);
}
exports.PRIME_SQL_DIAGNOSTICS_ID = 'RB-PRIME-SQL-DIAGNOSTICS-001';
exports.PRIME_SQL_DIAGNOSTICS_SCRIPT = 'Scripts/rb_prime_sql_diagnostics_001.py';
function primeSqlDiagnosticsRegistration(env = process.env) {
    return {
        ...gadgetAuditBackendRepairRegistration(env),
        runbookId: exports.PRIME_SQL_DIAGNOSTICS_ID,
        title: 'Install fixed Prime credential-safe SQLSTATE diagnostic image',
        disabledForExecution: env['RUNBOOK_ENABLE_PRIME_SQL_DIAGNOSTICS'] !== 'true',
        scriptPath: exports.PRIME_SQL_DIAGNOSTICS_SCRIPT,
        specPath: `config/runbooks/${exports.PRIME_SQL_DIAGNOSTICS_ID}.yaml`,
        requiredParams: ['image', 'expectedDeploymentUid', 'expectedSpecSha256',
            'execute', 'executionIntentObject'],
        optionalParams: [],
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.PRIME_SQL_DIAGNOSTICS_ID}`,
        autoRollbackOnFailure: false,
        note: 'Fixed diagnostic image only; accepts an unavailable baseline. COMPLETED means image spec installed, not service healed. No credential reads, configuration changes, fallback or ingress cutover.',
    };
}
function dispatchPrimeSqlDiagnostics(root, correlationId, confirmationPhrase, parameters, approval, publicKeyPem) {
    return dispatchVerifiedRepair(root, correlationId, confirmationPhrase, parameters, approval, publicKeyPem, exports.PRIME_SQL_DIAGNOSTICS_ID, exports.PRIME_SQL_DIAGNOSTICS_SCRIPT);
}
function dispatchVerifiedRepair(root, correlationId, confirmationPhrase, parameters, approval, publicKeyPem, runbookId, script) {
    if (approval.runbookId !== runbookId
        || approval.correlationId !== correlationId
        || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`
        || !publicKeyPem) {
        throw new Error('Verified backend approval context missing or mismatched');
    }
    return (0, asyncProcess_1.runAsyncProcess)('python', [(0, node_path_1.join)(root, script)], {
        cwd: root,
        timeoutMs: 1_800_000,
        env: {
            ...process.env,
            REPO_ROOT: root,
            PYTHONUTF8: '1',
            KORENET_RUNBOOK_ID: runbookId,
            KORENET_CORRELATION_ID: correlationId,
            KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
            KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
            KORENET_APPROVAL_EXPIRES_AT: approval.expiresAt,
            KORENET_APPROVED_AUTHORITY_ID: approval.authorityId,
            KORENET_APPROVED_AUTHORITY_ROLE: approval.authorityRole,
            KORENET_APPROVED_SOURCE_CHANNEL: approval.sourceChannel,
            KORENET_APPROVED_PUBLIC_KEY_SHA256: (0, node_crypto_1.createHash)('sha256').update(publicKeyPem).digest('hex'),
        },
    });
}
//# sourceMappingURL=gadgetAuditBackendRepair.js.map