export const INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID = 'RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001';
export const INGRESS_ATOMIC_ROLLOUT_SCRIPT = 'Scripts/rb_ingress_nginx_atomic_rollout_001.py';

export function ingressAtomicRolloutRegistration(env: NodeJS.ProcessEnv = process.env) {
  return {
    runbookId: INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID,
    title: 'Fixed-target shared ingress atomic configuration image rollout',
    registered: true as const,
    disabledForExecution: env['RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT'] !== 'true',
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true as const,
    executable: true,
    executionPath: 'python-script',
    scriptPath: INGRESS_ATOMIC_ROLLOUT_SCRIPT,
    specPath: `config/runbooks/${INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID}.yaml`,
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
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID}`,
    risk: 'HIGH' as const,
    registrationStatus: 'PENDING_IMPLEMENTATION' as const,
    implementationStatus: 'AUTHORED_INERT' as const,
    note: 'Disabled unless explicitly enabled after reviewed registration and permissions. Image-only ingress-nginx/ingress-nginx-controller rollout, full-spec CAS and owned-pod rollback attestation. No permission grant or callback execution; separate actual reload/route acceptance required.',
  };
}
