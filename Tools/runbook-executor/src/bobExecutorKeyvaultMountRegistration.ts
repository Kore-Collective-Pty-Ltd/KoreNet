export const BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID = 'RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001';
export const BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT = 'Scripts/rb_bob_executor_keyvault_mount_001.py';

export function bobExecutorKeyvaultMountRegistration(env: NodeJS.ProcessEnv = process.env) {
  return {
    runbookId: BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID,
    title: 'Existing Bob executor Key Vault CSI credential mount',
    registered: true as const,
    disabledForExecution: env['RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT'] !== 'true',
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true as const,
    executable: true,
    executionPath: 'python-script',
    scriptPath: BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT,
    specPath: `config/runbooks/${BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID}.yaml`,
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
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID}`,
    risk: 'HIGH' as const,
    registrationStatus: 'ACTIVE' as const,
    implementationStatus: 'READY' as const,
    note: 'Implemented adapter; enabled only by the explicit runtime flag. Mounts only hash-bound existing Bob identity references through CSI. Signed approval, exact confirmation, PNR, tenant and nonce checks remain required. Preserves image/replicas/identity and unrelated settings; does not read credentials, change access, delete vault objects or establish mutual trust from pod readiness.',
  };
}
