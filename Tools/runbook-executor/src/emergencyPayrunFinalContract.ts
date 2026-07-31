export const EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID = 'RB-EMERGENCY-PAYRUN-FINAL-001';

export const EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS = [
  'trialRun',
  'topologyHydrationEvidence',
  'pathwaysClear',
  'cardsVault',
  'vaultMasterSynced',
  'vaultPairingsResolved',
  'bopCode',
  'purposeCode',
  'emp201Prn',
  'employmentContractRegistrationEvidence',
] as const;

export const EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS = [
  'employeeIds',
  'paymentRoute',
  'payrollTemplatePath',
  'currency',
  'execute',
] as const;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isEvidence(value: unknown): boolean {
  return (
    (typeof value === 'string' && value.trim().length > 0) ||
    (isRecord(value) && Object.keys(value).length > 0)
  );
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

export function validateEmergencyPayrunFinalParameters(
  parameters: Record<string, unknown>
): void {
  const allowed = new Set<string>([
    ...EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS,
    ...EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS,
  ]);
  const missing = EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS.filter(
    (name) => !Object.prototype.hasOwnProperty.call(parameters, name)
  );
  const unknown = Object.keys(parameters).filter((name) => !allowed.has(name));

  if (missing.length > 0) {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} missing required parameters: ${missing.join(', ')}`
    );
  }
  if (unknown.length > 0) {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} rejected unknown parameters: ${unknown.join(', ')}`
    );
  }
  if (parameters.trialRun !== true) {
    throw new Error(`[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires trialRun=true`);
  }
  if (parameters.execute === true) {
    throw new Error(`[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} refuses execute=true`);
  }
  if (!isEvidence(parameters.topologyHydrationEvidence)) {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires non-empty topologyHydrationEvidence`
    );
  }
  if (typeof parameters.pathwaysClear !== 'boolean') {
    throw new Error(`[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires boolean pathwaysClear`);
  }
  if (!isRecord(parameters.cardsVault)) {
    throw new Error(`[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires cardsVault object`);
  }
  const vaultId = parameters.cardsVault.vault_id;
  const accountRef = parameters.cardsVault.account_ref;
  if (!isNonEmptyString(vaultId) && !isNonEmptyString(accountRef)) {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires cardsVault.vault_id or cardsVault.account_ref`
    );
  }
  if (typeof parameters.vaultMasterSynced !== 'boolean') {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires boolean vaultMasterSynced`
    );
  }
  if (typeof parameters.vaultPairingsResolved !== 'boolean') {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires boolean vaultPairingsResolved`
    );
  }
  for (const name of ['bopCode', 'purposeCode', 'emp201Prn'] as const) {
    if (!isNonEmptyString(parameters[name])) {
      throw new Error(`[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires non-empty ${name}`);
    }
  }
  if (!isEvidence(parameters.employmentContractRegistrationEvidence)) {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} requires non-empty employmentContractRegistrationEvidence`
    );
  }

  if (parameters.employeeIds !== undefined) {
    if (
      !Array.isArray(parameters.employeeIds) ||
      parameters.employeeIds.length !== 1 ||
      parameters.employeeIds[0] !== 'EMP-001'
    ) {
      throw new Error(
        `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} employeeIds must equal ["EMP-001"]`
      );
    }
  }
  if (parameters.paymentRoute !== undefined) {
    const route = String(parameters.paymentRoute).trim().toUpperCase();
    if (!['CHOICE_REQUIRED', 'KOREID', 'ACCOUNT'].includes(route)) {
      throw new Error(
        `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} paymentRoute must be CHOICE_REQUIRED, KOREID, or ACCOUNT`
      );
    }
  }
  if (parameters.payrollTemplatePath !== undefined && !isNonEmptyString(parameters.payrollTemplatePath)) {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} payrollTemplatePath must be a non-empty string`
    );
  }
  if (
    parameters.currency !== undefined &&
    (typeof parameters.currency !== 'string' || !/^[A-Za-z]{3}$/.test(parameters.currency.trim()))
  ) {
    throw new Error(
      `[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} currency must be a three-letter code`
    );
  }
  if (parameters.execute !== undefined && parameters.execute !== false) {
    throw new Error(`[SECURITY] ${EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID} execute must be false`);
  }
}
