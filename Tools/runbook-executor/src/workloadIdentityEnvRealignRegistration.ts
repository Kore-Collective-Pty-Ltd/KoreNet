export const WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID = 'RB-WORKLOAD-IDENTITY-ENV-REALIGN-001';
export const WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT = 'Scripts/rb_workload_identity_env_realign_001.py';

export function workloadIdentityEnvRealignRegistration(env: NodeJS.ProcessEnv = process.env) {
  return {
    runbookId: WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID,
    title: 'Fixed-target workload identity environment realignment',
    registered: true as const,
    disabledForExecution: env['RUNBOOK_DISABLE_WORKLOAD_IDENTITY_ENVREALIGN'] === 'true',
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true as const,
    executable: true,
    executionPath: 'python-script',
    scriptPath: WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT,
    specPath: 'config/runbooks/RB-WORKLOAD-IDENTITY-ENV-REALIGN-001.yaml',
    requiredParams: ['expectedDeployments', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    durableNonceRequired: true,
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID}`,
    risk: 'HIGH' as const,
    registrationStatus: 'ACTIVE' as const,
    implementationStatus: 'READY' as const,
    note: 'Dry-run by default. Fixed banks/korerouter/koreone-card-issuance deployments only. UID/resourceVersion/template-hash checked removal of stale explicit AZURE_CLIENT_ID and AZURE_TENANT_ID so per-service-account federated workload identity is projected. No secret values, RBAC, images or financial state changed.',
  };
}
