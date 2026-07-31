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
}
