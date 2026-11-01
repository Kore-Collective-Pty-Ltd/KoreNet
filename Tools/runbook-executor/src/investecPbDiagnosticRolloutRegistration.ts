export const INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID = 'RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001';
export const INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT = 'Scripts/rb_investec_pb_diagnostic_rollout_001.py';

export function investecPbDiagnosticRolloutRegistration(env: NodeJS.ProcessEnv = process.env) {
  return {
    runbookId: INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID,
    title: 'Fixed-target Investec OAuth diagnostics image rollout and read-only probe',
    registered: true as const,
    disabledForExecution: env['RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT'] !== 'true',
    eligibleOnlyAfterArming: true as const,
    executionIntentRequired: true as const,
    executable: true,
    executionPath: 'python-script',
    scriptPath: INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT,
    specPath: `config/runbooks/${INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID}.yaml`,
    requiredParams: [
      'image', 'expectedCurrentImage', 'expectedDeploymentUid', 'expectedGeneration',
      'expectedSpecSha256', 'verificationReceiptSha256', 'executionIntentObject',
    ],
    optionalParams: ['execute'],
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID}`,
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    durableNonceRequired: true,
    autoRollbackOnFailure: true,
    risk: 'HIGH' as const,
    registrationStatus: 'ACTIVE' as const,
    implementationStatus: 'READY' as const,
    note: 'Owner-approved fixed default/investec-pb UID and reviewed immutable image pair only. Disabled until explicit release enablement. Full-spec and generation fencing, owned-pod digest verification, guarded rollback, GET-only account probe. A collected OAuth rejection is not a repaired bank connection. No credentials, RBAC, allocations or financial execution.',
  };
}
