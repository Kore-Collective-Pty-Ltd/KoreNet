import { gadgetAuditReadRegistration } from './gadgetAuditReadRegistration';

export const CHAT_GADGET_SCRIPT_HANDLERS: Readonly<Record<string, string>> = {
  'RB-CHAT-GATEWAY-ROLLOUT-001': 'Scripts/rb_chat_gateway_rollout_001.py',
  'RB-GADGET-PORTAL-ROLLOUT-001': 'Scripts/rb_gadget_portal_rollout_001.py',
  'RB-GADGET-AUDIT-BACKENDS-REPAIR-001': 'Scripts/rb_gadget_audit_backends_repair_001.py',
  'RB-GADGET-AUDIT-READ-PREREQUISITES-001': 'Scripts/rb_gadget_audit_read_prerequisites_001.py',
};

export function chatGadgetRolloutRegistrations(env: NodeJS.ProcessEnv = process.env) {
  return [...[
    {
      runbookId: 'RB-CHAT-GATEWAY-ROLLOUT-001',
      title: 'Fixed-target Chat gateway audit web image rollout',
      disabledForExecution: env['RUNBOOK_ENABLE_CHAT_GATEWAY_ROLLOUT'] !== 'true',
      setsCustomerVisible: true,
      requiredParams: ['image', 'expectedCurrentImage', 'expectedDeploymentUid',
        'expectedDeploymentSpecSha256', 'executionIntentObject'],
    },
    {
      runbookId: 'RB-GADGET-PORTAL-ROLLOUT-001',
      title: 'Fixed-target Gadget web image and existing HTTP ingress cutover',
      disabledForExecution: env['RUNBOOK_ENABLE_GADGET_PORTAL_ROLLOUT'] !== 'true',
      setsCustomerVisible: true,
      requiredParams: ['image', 'expectedCurrentImage', 'expectedDeploymentUid',
        'expectedDeploymentSpecSha256', 'expectedIngressUid',
        'expectedIngressSnapshotSha256', 'expectedProductFabricSha256', 'executionIntentObject'],
    },
    {
      runbookId: 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001',
      title: 'Fixed-target audit backend readiness and scoped audit sender repair',
      disabledForExecution: env['RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR'] !== 'true',
      setsCustomerVisible: false,
      requiredParams: ['primeImage', 'omegaImage', 'primeRollbackImage', 'omegaRollbackImage',
        'expectedPrimeUid', 'expectedOmegaUid', 'expectedPrimeSpecSha256',
        'expectedOmegaSpecSha256', 'artifactsSha256', 'allowAuditSenderGrant', 'executionIntentObject'],
    },
  ].map((entry) => ({
    ...entry,
    registered: true as const,
    eligibleOnlyAfterArming: true as const,
    executionIntentRequired: true as const,
    executable: true,
    executionPath: 'python-script',
    scriptPath: CHAT_GADGET_SCRIPT_HANDLERS[entry.runbookId]!,
    specPath: `config/runbooks/${entry.runbookId}.yaml`,
    optionalParams: ['execute'],
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${entry.runbookId}`,
    movesMoney: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    autoRollbackOnFailure: true,
    risk: 'HIGH' as const,
    registrationStatus: 'ACTIVE' as const,
    implementationStatus: 'READY' as const,
    note: 'Owner-authorized source registration; disabled until explicit reviewed release enablement. Dry-run by default. Execution gates and trusted authorities are unchanged. Backend audit sender grants require separate explicit signed consent.',
  })), gadgetAuditReadRegistration(env)];
}
