"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT = exports.KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID = void 0;
exports.korechainIngressHttpRepairRegistration = korechainIngressHttpRepairRegistration;
exports.KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID = 'RB-KORECHAIN-INGRESS-HTTP-REPAIR-001';
exports.KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT = 'Scripts/rb_korechain_ingress_http_repair_001.py';
function korechainIngressHttpRepairRegistration(env = process.env) {
    return {
        runbookId: exports.KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID,
        title: 'Fixed-target korechain-api ingress HTTP backend repair',
        registered: true,
        disabledForExecution: env['RUNBOOK_DISABLE_KORECHAIN_INGRESS_HTTP_REPAIR'] === 'true',
        eligibleOnlyAfterArming: true,
        executionIntentRequired: true,
        executable: true,
        executionPath: 'python-script',
        scriptPath: exports.KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT,
        specPath: 'config/runbooks/RB-KORECHAIN-INGRESS-HTTP-REPAIR-001.yaml',
        requiredParams: [
            'expectedIngressUid', 'expectedResourceVersion', 'expectedSpecSha256', 'executionIntentObject',
        ],
        optionalParams: ['execute'],
        movesMoney: false,
        setsCustomerVisible: true,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        durableNonceRequired: true,
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID}`,
        risk: 'HIGH',
        registrationStatus: 'ACTIVE',
        implementationStatus: 'READY',
        note: 'Dry-run by default. Fixed korenet/korenet-akskoreneet-korechain-api ingress only; UID/resourceVersion/spec-hash checked JSON patch changes only backend service port to 8080 and backend protocol to HTTP, then verifies external /health. No image, secret, permission, scaling or financial change.',
    };
}
//# sourceMappingURL=korechainIngressHttpRepairRegistration.js.map