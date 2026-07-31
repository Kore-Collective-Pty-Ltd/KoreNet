import {
  EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS,
  EMERGENCY_PAYRUN_FINAL_REQUIRED_PARAMS,
  validateEmergencyPayrunFinalParameters,
} from './emergencyPayrunFinalContract';

function validParameters(): Record<string, unknown> {
  return {
    trialRun: true,
    topologyHydrationEvidence: 'TOPOLOGY-RECEIPT-001',
    pathwaysClear: true,
    cardsVault: { vault_id: 'VLT-CARD-001' },
    vaultMasterSynced: true,
    vaultPairingsResolved: true,
    bopCode: 'SALARY',
    purposeCode: 'PAYROLL',
    emp201Prn: 'EMP201-001',
    employmentContractRegistrationEvidence: 'LABOUR-RECEIPT-001',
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
    const parameters: Record<string, unknown> = {
      ...validParameters(),
      employeeIds: ['EMP-001'],
      paymentRoute: 'ACCOUNT',
      payrollTemplatePath: 'Payslip_Template.docx',
      currency: 'ZAR',
      execute: false,
    };
    expect(Object.keys(parameters)).toEqual(
      expect.arrayContaining([...EMERGENCY_PAYRUN_FINAL_OPTIONAL_PARAMS])
    );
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

  it('rejects malformed required values before approval', () => {
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), cardsVault: {} })
    ).toThrow('requires cardsVault.vault_id or cardsVault.account_ref');
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), pathwaysClear: 'yes' })
    ).toThrow('requires boolean pathwaysClear');
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), bopCode: '' })
    ).toThrow('requires non-empty bopCode');
    expect(() =>
      validateEmergencyPayrunFinalParameters({
        ...validParameters(),
        employmentContractRegistrationEvidence: {},
      })
    ).toThrow('requires non-empty employmentContractRegistrationEvidence');
    expect(() =>
      validateEmergencyPayrunFinalParameters({
        ...validParameters(),
        topologyHydrationEvidence: { junk: true },
      })
    ).toThrow('requires non-empty topologyHydrationEvidence');
  });

  it('rejects malformed optional values before approval', () => {
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), employeeIds: ['EMP-002'] })
    ).toThrow('employeeIds must equal ["EMP-001"]');
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), paymentRoute: 'WIRE' })
    ).toThrow('paymentRoute must be CHOICE_REQUIRED, KOREID, or ACCOUNT');
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), currency: 'RAND' })
    ).toThrow('currency must be a three-letter code');
    expect(() =>
      validateEmergencyPayrunFinalParameters({ ...validParameters(), execute: 'false' })
    ).toThrow('execute must be false');
  });
});
