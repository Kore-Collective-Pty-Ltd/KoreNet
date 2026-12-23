"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT = exports.WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID = void 0;
exports.workloadIdentityEnvRealignRegistration = workloadIdentityEnvRealignRegistration;
exports.WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID = 'RB-WORKLOAD-IDENTITY-ENV-REALIGN-001';
exports.WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT = 'Scripts/rb_workload_identity_env_realign_001.py';
function workloadIdentityEnvRealignRegistration(env = process.env) {
    return {
        runbookId: exports.WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID,
        title: 'Fixed-target workload identity environment realignment',
        registered: true,
        disabledForExecution: env['RUNBOOK_DISABLE_WORKLOAD_IDENTITY_ENVREALIGN'] === 'true',
        eligibleOnlyAfterArming: true,
        executionIntentRequired: true,
        executable: true,
        executionPath: 'python-script',
        scriptPath: exports.WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT,
        specPath: 'config/runbooks/RB-WORKLOAD-IDENTITY-ENV-REALIGN-001.yaml',
        requiredParams: ['expectedDeployments', 'executionIntentObject'],
        optionalParams: ['execute'],
        movesMoney: false,
        setsCustomerVisible: true,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        durableNonceRequired: true,
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID}`,
        risk: 'HIGH',
        registrationStatus: 'ACTIVE',
        implementationStatus: 'READY',
        note: 'Dry-run by default. Fixed banks/korerouter/koreone-card-issuance deployments only. UID/resourceVersion/template-hash checked removal of stale explicit AZURE_CLIENT_ID and AZURE_TENANT_ID so per-service-account federated workload identity is projected. No secret values, RBAC, images or financial state changed.',
    };
}
//# sourceMappingURL=workloadIdentityEnvRealignRegistration.js.map