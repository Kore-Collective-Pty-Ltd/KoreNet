"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT = exports.BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID = void 0;
exports.bobExecutorKeyvaultMountRegistration = bobExecutorKeyvaultMountRegistration;
exports.BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID = 'RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001';
exports.BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT = 'Scripts/rb_bob_executor_keyvault_mount_001.py';
function bobExecutorKeyvaultMountRegistration(env = process.env) {
    return {
        runbookId: exports.BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID,
        title: 'Existing Bob executor Key Vault CSI credential mount',
        registered: true,
        disabledForExecution: env['RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT'] !== 'true',
        eligibleOnlyAfterArming: true,
        executionIntentRequired: true,
        executable: true,
        executionPath: 'python-script',
        scriptPath: exports.BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT,
        specPath: `config/runbooks/${exports.BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID}.yaml`,
        requiredParams: [
            'expectedDeploymentUid', 'expectedGeneration', 'expectedSpecSha256',
            'expectedCurrentImage', 'spcSha256', 'patchSha256', 'executionIntentObject',
        ],
        optionalParams: ['execute'],
        movesMoney: false,
        setsCustomerVisible: false,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        durableNonceRequired: true,
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID}`,
        risk: 'HIGH',
        registrationStatus: 'ACTIVE',
        implementationStatus: 'READY',
        note: 'Implemented adapter; enabled only by the explicit runtime flag. Mounts only hash-bound existing Bob identity references through CSI. Signed approval, exact confirmation, PNR, tenant and nonce checks remain required. Preserves image/replicas/identity and unrelated settings; does not read credentials, change access, delete vault objects or establish mutual trust from pod readiness.',
    };
}
//# sourceMappingURL=bobExecutorKeyvaultMountRegistration.js.map