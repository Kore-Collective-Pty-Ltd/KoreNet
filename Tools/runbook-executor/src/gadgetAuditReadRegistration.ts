import { GADGET_AUDIT_READ_ID } from './gadgetAuditReadDispatch';

export const GADGET_AUDIT_READ_SCRIPT = 'Scripts/rb_gadget_audit_read_prerequisites_001.py';

export function gadgetAuditReadRegistration(env: NodeJS.ProcessEnv = process.env) {
  return {
    runbookId: GADGET_AUDIT_READ_ID,
    title: 'Install two named Gadget audit reads through independent OIDC workflow',
    registered: true as const,
    disabledForExecution: env['RUNBOOK_ENABLE_GADGET_AUDIT_READ_PREREQUISITES'] !== 'true',
    eligibleOnlyAfterArming: true as const,
    executionIntentRequired: true as const,
    executable: true,
    executionPath: 'fixed-scope-oidc-workflow',
    scriptPath: GADGET_AUDIT_READ_SCRIPT,
    specPath: `config/runbooks/${GADGET_AUDIT_READ_ID}.yaml`,
    requiredParams: ['sourceSha', 'manifestSha256', 'expectedRegistryUid',
      'expectedRegistryResourceVersion', 'executionIntentObject'],
    optionalParams: ['execute'],
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${GADGET_AUDIT_READ_ID}`,
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    autoRollbackOnFailure: false,
    risk: 'HIGH' as const,
    registrationStatus: 'ACTIVE' as const,
    implementationStatus: 'READY' as const,
    note: 'Default-disabled. Original RS256 approval, current public registry and PNR are reverified before each independent OIDC write. ACCEPTED is dispatch only. Existing objects and workflow replay are refused; partial results require reconciliation. No backend retry or ingress change.',
  };
}
