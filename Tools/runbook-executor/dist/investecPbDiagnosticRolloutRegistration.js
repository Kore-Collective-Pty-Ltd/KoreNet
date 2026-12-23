"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT = exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID = void 0;
exports.investecPbDiagnosticRolloutRegistration = investecPbDiagnosticRolloutRegistration;
exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID = 'RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001';
exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT = 'Scripts/rb_investec_pb_diagnostic_rollout_001.py';
function investecPbDiagnosticRolloutRegistration(env = process.env) {
    return {
        runbookId: exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID,
        title: 'Fixed-target Investec OAuth diagnostics image rollout and read-only probe',
        registered: true,
        disabledForExecution: env['RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT'] !== 'true',
        eligibleOnlyAfterArming: true,
        executionIntentRequired: true,
        executable: true,
        executionPath: 'python-script',
        scriptPath: exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT,
        specPath: `config/runbooks/${exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID}.yaml`,
        requiredParams: [
            'image', 'expectedCurrentImage', 'expectedDeploymentUid', 'expectedGeneration',
            'expectedSpecSha256', 'verificationReceiptSha256', 'executionIntentObject',
        ],
        optionalParams: ['execute'],
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID}`,
        movesMoney: false,
        setsCustomerVisible: false,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        durableNonceRequired: true,
        autoRollbackOnFailure: true,
        risk: 'HIGH',
        registrationStatus: 'ACTIVE',
        implementationStatus: 'READY',
        note: 'Owner-approved fixed default/investec-pb UID and reviewed immutable image pair only. Disabled until explicit release enablement. Full-spec and generation fencing, owned-pod digest verification, guarded rollback, GET-only account probe. A collected OAuth rejection is not a repaired bank connection. No credentials, RBAC, allocations or financial execution.',
    };
}
//# sourceMappingURL=investecPbDiagnosticRolloutRegistration.js.map