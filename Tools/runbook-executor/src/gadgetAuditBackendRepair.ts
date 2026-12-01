import { createHash } from 'node:crypto';
import { join } from 'node:path';
import type { ApprovalEnvelope } from './approvalEnvelope';
import { runAsyncProcess } from './asyncProcess';

export const GADGET_BACKEND_REPAIR_ID = 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001';
export const GADGET_BACKEND_REPAIR_SCRIPT = 'Scripts/rb_gadget_audit_backends_repair_001.py';

export function gadgetAuditBackendRepairRegistration(env: NodeJS.ProcessEnv = process.env) {
  return {
    runbookId: GADGET_BACKEND_REPAIR_ID,
    title: 'Fixed-target audit backend readiness and scoped audit sender repair',
    registered: true as const,
    disabledForExecution: env['RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR'] !== 'true',
    eligibleOnlyAfterArming: true as const,
    executionIntentRequired: true as const,
    executable: true,
    executionPath: 'python-script',
    scriptPath: GADGET_BACKEND_REPAIR_SCRIPT,
    specPath: `config/runbooks/${GADGET_BACKEND_REPAIR_ID}.yaml`,
    requiredParams: ['primeImage', 'omegaImage', 'primeRollbackImage', 'omegaRollbackImage',
      'expectedPrimeUid', 'expectedOmegaUid', 'expectedPrimeSpecSha256',
      'expectedOmegaSpecSha256', 'artifactsSha256', 'allowAuditSenderGrant', 'executionIntentObject'],
    optionalParams: ['execute'],
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${GADGET_BACKEND_REPAIR_ID}`,
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    autoRollbackOnFailure: true,
    risk: 'HIGH' as const,
    registrationStatus: 'ACTIVE' as const,
    implementationStatus: 'READY' as const,
    note: 'Default-disabled. Exact backend baselines and artifacts; current authority, expiry and PNR rechecked before every mutation. Scoped audit sender grants require signed consent. No Gadget ingress changes.',
  };
}

export function dispatchGadgetAuditBackendRepair(
  root: string,
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>,
  approval: ApprovalEnvelope,
  publicKeyPem: string,
) {
  return dispatchVerifiedRepair(root, correlationId, confirmationPhrase, parameters,
    approval, publicKeyPem, GADGET_BACKEND_REPAIR_ID, GADGET_BACKEND_REPAIR_SCRIPT);
}

export const PRIME_SQL_DIAGNOSTICS_ID = 'RB-PRIME-SQL-DIAGNOSTICS-001';
export const PRIME_SQL_DIAGNOSTICS_SCRIPT = 'Scripts/rb_prime_sql_diagnostics_001.py';

export function primeSqlDiagnosticsRegistration(env: NodeJS.ProcessEnv = process.env) {
  return {
    ...gadgetAuditBackendRepairRegistration(env),
    runbookId: PRIME_SQL_DIAGNOSTICS_ID,
    title: 'Install fixed Prime credential-safe SQLSTATE diagnostic image',
    disabledForExecution: env['RUNBOOK_ENABLE_PRIME_SQL_DIAGNOSTICS'] !== 'true',
    scriptPath: PRIME_SQL_DIAGNOSTICS_SCRIPT,
    specPath: `config/runbooks/${PRIME_SQL_DIAGNOSTICS_ID}.yaml`,
    requiredParams: ['image', 'expectedDeploymentUid', 'expectedSpecSha256',
      'execute', 'executionIntentObject'],
    optionalParams: [],
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${PRIME_SQL_DIAGNOSTICS_ID}`,
    autoRollbackOnFailure: false,
    note: 'Fixed diagnostic image only; accepts an unavailable baseline. COMPLETED means image spec installed, not service healed. No credential reads, configuration changes, fallback or ingress cutover.',
  };
}

export function dispatchPrimeSqlDiagnostics(
  root: string, correlationId: string, confirmationPhrase: string,
  parameters: Record<string, unknown>, approval: ApprovalEnvelope, publicKeyPem: string,
) {
  return dispatchVerifiedRepair(root, correlationId, confirmationPhrase, parameters,
    approval, publicKeyPem, PRIME_SQL_DIAGNOSTICS_ID, PRIME_SQL_DIAGNOSTICS_SCRIPT);
}

function dispatchVerifiedRepair(
  root: string, correlationId: string, confirmationPhrase: string,
  parameters: Record<string, unknown>, approval: ApprovalEnvelope, publicKeyPem: string,
  runbookId: string, script: string,
) {
  if (approval.runbookId !== runbookId
    || approval.correlationId !== correlationId
    || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`
    || !publicKeyPem) {
    throw new Error('Verified backend approval context missing or mismatched');
  }
  return runAsyncProcess('python', [join(root, script)], {
    cwd: root,
    timeoutMs: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT: root,
      PYTHONUTF8: '1',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_APPROVAL_EXPIRES_AT: approval.expiresAt,
      KORENET_APPROVED_AUTHORITY_ID: approval.authorityId,
      KORENET_APPROVED_AUTHORITY_ROLE: approval.authorityRole,
      KORENET_APPROVED_SOURCE_CHANNEL: approval.sourceChannel,
      KORENET_APPROVED_PUBLIC_KEY_SHA256: createHash('sha256').update(publicKeyPem).digest('hex'),
    },
  });
}
