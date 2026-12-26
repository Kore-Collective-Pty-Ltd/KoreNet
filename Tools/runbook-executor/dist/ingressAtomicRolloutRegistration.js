"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.INGRESS_ATOMIC_ROLLOUT_SCRIPT = exports.INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID = void 0;
exports.ingressAtomicRolloutRegistration = ingressAtomicRolloutRegistration;
exports.INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID = 'RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001';
exports.INGRESS_ATOMIC_ROLLOUT_SCRIPT = 'Scripts/rb_ingress_nginx_atomic_rollout_001.py';
function ingressAtomicRolloutRegistration(env = process.env) {
    return {
        runbookId: exports.INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID,
        title: 'Fixed-target shared ingress atomic configuration image rollout',
        registered: true,
        disabledForExecution: env['RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT'] !== 'true',
        eligibleOnlyAfterArming: true,
        executionIntentRequired: true,
        executable: true,
        executionPath: 'python-script',
        scriptPath: exports.INGRESS_ATOMIC_ROLLOUT_SCRIPT,
        specPath: `config/runbooks/${exports.INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID}.yaml`,
        requiredParams: [
            'image', 'expectedCurrentImage', 'rollbackImage', 'expectedDeploymentUid',
            'expectedGeneration', 'verificationReceiptSha256', 'executionIntentObject',
        ],
        optionalParams: ['execute'],
        movesMoney: false,
        setsCustomerVisible: true,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        durableNonceRequired: true,
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID}`,
        risk: 'HIGH',
        registrationStatus: 'PENDING_IMPLEMENTATION',
        implementationStatus: 'AUTHORED_INERT',
        note: 'Disabled unless explicitly enabled after reviewed registration and permissions. Image-only ingress-nginx/ingress-nginx-controller rollout, full-spec CAS and owned-pod rollback attestation. No permission grant or callback execution; separate actual reload/route acceptance required.',
    };
}
//# sourceMappingURL=ingressAtomicRolloutRegistration.js.map