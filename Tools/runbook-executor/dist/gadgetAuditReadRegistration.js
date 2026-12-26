"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.GADGET_AUDIT_READ_SCRIPT = void 0;
exports.gadgetAuditReadRegistration = gadgetAuditReadRegistration;
const gadgetAuditReadDispatch_1 = require("./gadgetAuditReadDispatch");
exports.GADGET_AUDIT_READ_SCRIPT = 'Scripts/rb_gadget_audit_read_prerequisites_001.py';
function gadgetAuditReadRegistration(env = process.env) {
    return {
        runbookId: gadgetAuditReadDispatch_1.GADGET_AUDIT_READ_ID,
        title: 'Install two named Gadget audit reads through independent OIDC workflow',
        registered: true,
        disabledForExecution: env['RUNBOOK_ENABLE_GADGET_AUDIT_READ_PREREQUISITES'] !== 'true',
        eligibleOnlyAfterArming: true,
        executionIntentRequired: true,
        executable: true,
        executionPath: 'fixed-scope-oidc-workflow',
        scriptPath: exports.GADGET_AUDIT_READ_SCRIPT,
        specPath: `config/runbooks/${gadgetAuditReadDispatch_1.GADGET_AUDIT_READ_ID}.yaml`,
        requiredParams: ['sourceSha', 'manifestSha256', 'expectedRegistryUid',
            'expectedRegistryResourceVersion', 'executionIntentObject'],
        optionalParams: ['execute'],
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${gadgetAuditReadDispatch_1.GADGET_AUDIT_READ_ID}`,
        movesMoney: false,
        setsCustomerVisible: false,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        autoRollbackOnFailure: false,
        risk: 'HIGH',
        registrationStatus: 'ACTIVE',
        implementationStatus: 'READY',
        note: 'Default-disabled. Original RS256 approval, current public registry and PNR are reverified before each independent OIDC write. ACCEPTED is dispatch only. Existing objects and workflow replay are refused; partial results require reconciliation. No backend retry or ingress change.',
    };
}
//# sourceMappingURL=gadgetAuditReadRegistration.js.map