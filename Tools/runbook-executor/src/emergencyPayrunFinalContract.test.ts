import {
  EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS,
  EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS,
  validateEmergencyPayrunFinalParameters,
} from './emergencyPayrunFinalContract';

function validParameters(): Record<string, unknown> {
  return {
    trialRun: true,
    topologyHydrationEvidence: { receipt: 'topology' },
    pathwaysClear: true,
    cardsVault: { vault_id: 'VLT-CARD-001' },
    vaultMasterSynced: true,
    vaultPairingsResolved: true,
    bopCode: 'SALARY',
    purposeCode: 'PAYROLL',
    emp201Prn: 'EMP201-001',
    employmentContractRegistrationEvidence: { receipt: 'labour' },
  };
}

describe('Emergency Payrun Final parameter contract', () => {
  it('accepts the required trial-only parameter set', () => {
    expect(() => validateEmergencyPayrunFinalParameters(validParameters())).not.toThrow();
  });

  it('rejects every missing required parameter', () => {
    for (const required of EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS) {
      const parameters = validParameters();
      delete parameters[required];
      expect(() => validateEmergencyPayrunFinalParameters(parameters)).toThrow(
        `missing required parameters: ${required}`
      );
    }
  });

  it('accepts declared optional parameters and rejects unknown fields', () => {
    const parameters = validParameters();
    for (const optional of EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS) {
      parameters[optional] = optional === 'execute' ? false : 'value';
    }
    expect(() => validateEmergencyPayrunFinalParameters(parameters)).not.toThrow();

    parameters.unreviewedOverride = true;
    expect(() => validateEmergencyPayrunFinalParameters(parameters)).toThrow(
      'rejected unknown parameters: unreviewedOverride'
    );
  });

  it('requires trialRun=true and refuses execute=true', () => {
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), trialRun: false })
    ).toThrow('requires trialRun=true');
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), execute: true })
    ).toThrow('refuses execute=true');
  });
});
