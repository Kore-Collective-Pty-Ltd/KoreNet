import {
  executeStdbankBwMaidenR7_7m,
  STDBANK_BW_MAIDEN_AMOUNT,
  STDBANK_BW_MAIDEN_BENEFICIARY_BIC,
  STDBANK_BW_MAIDEN_BENEFICIARY_ID,
  STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID,
  STDBANK_BW_MAIDEN_REFERENCE,
  STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID,
  STDBANK_BW_MAIDEN_SOURCE_VAULT_ID,
  StdbankBwMaidenConfig,
  StdbankBwMaidenRequest,
} from './stdbankBwMaidenZar7777777Runbook';

const correlationId = '3d2b1a90-6f5e-4c7d-9a8b-1e0f2c3d4b5a';
const parameters = {
  sourceVaultId: STDBANK_BW_MAIDEN_SOURCE_VAULT_ID,
  sourceTreasuryAccountId: STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID,
  beneficiaryId: STDBANK_BW_MAIDEN_BENEFICIARY_ID,
  beneficiaryBic: STDBANK_BW_MAIDEN_BENEFICIARY_BIC,
  amount: STDBANK_BW_MAIDEN_AMOUNT,
  currency: 'ZAR',
  reference: STDBANK_BW_MAIDEN_REFERENCE,
  debitEvidenceReference: 'SB-DEBIT-ADVICE-20260906-0001',
  creditEvidenceReference: 'SB-CREDIT-ADVICE-20260906-0002',
  bankReferenceOrUetr: 'SB-UETR-9f8e7d6c-5b4a-4c3d-8e1f-0a2b3c4d5e6f',
  executionIntentObject: {
    runbookId: STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID,
    requestedAction: 'RECORD_STDBANK_BW_MAIDEN_MANUAL_SETTLEMENT',
    verificationOnly: false,
  },
};
const config: StdbankBwMaidenConfig = {
  apiBaseUrl: 'http://korenet-api.default.svc.cluster.local:8080',
  apiToken: 'test-token',
  allowedHosts: ['korenet-api.default.svc.cluster.local'],
  timeoutMs: 30000,
  jwtSigningKeyFile: '/not-used-with-test-token',
};

describe('executeStdbankBwMaidenR7_7m', () => {
  it('records the manual settlement once real evidence is supplied and the recorder confirms it', async () => {
    const request: StdbankBwMaidenRequest = jest.fn(async (url, init) => {
      expect(url.pathname).toBe('/api/v1/standardbank/iso20022/inbound/pacs002');
      const body = JSON.parse(String(init.body));
      expect(body).toMatchObject({
        runbookId: STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID,
        sourceVaultId: STDBANK_BW_MAIDEN_SOURCE_VAULT_ID,
        debitEvidenceReference: parameters.debitEvidenceReference,
        creditEvidenceReference: parameters.creditEvidenceReference,
        bankReferenceOrUetr: parameters.bankReferenceOrUetr,
        idempotencyKey: correlationId,
      });
      return { status: 200, body: JSON.stringify({ success: true, recorded: true }) };
    });

    const result = await executeStdbankBwMaidenR7_7m({ parameters, correlationId, config, request });

    expect(result).toMatchObject({
      status: 'RECORDED',
      runbookId: STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID,
      movementExecuted: false,
      bankInstructionSent: false,
      paymentOrSettlementTriggered: false,
      debitEvidenceReference: parameters.debitEvidenceReference,
      creditEvidenceReference: parameters.creditEvidenceReference,
      bankReferenceOrUetr: parameters.bankReferenceOrUetr,
    });
    expect(request).toHaveBeenCalledTimes(1);
  });

  it.each(['debitEvidenceReference', 'creditEvidenceReference', 'bankReferenceOrUetr'])(
    'fails closed when %s is missing, never fabricating evidence',
    async (field) => {
      const request: StdbankBwMaidenRequest = jest.fn();
      const incomplete = { ...parameters, [field]: undefined };
      await expect(
        executeStdbankBwMaidenR7_7m({ parameters: incomplete, correlationId, config, request }),
      ).rejects.toThrow(`Missing required parameter: ${field}`);
      expect(request).not.toHaveBeenCalled();
    },
  );

  it('fails closed when a fixed parameter drifts from the approved value', async () => {
    const request: StdbankBwMaidenRequest = jest.fn();
    const drifted = { ...parameters, sourceTreasuryAccountId: 'SOV-SOME-OTHER-ACCOUNT' };
    await expect(
      executeStdbankBwMaidenR7_7m({ parameters: drifted, correlationId, config, request }),
    ).rejects.toThrow(`sourceTreasuryAccountId must be ${STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID}`);
    expect(request).not.toHaveBeenCalled();
  });

  it('rejects an executionIntentObject bound to a different runbook or action', async () => {
    const request: StdbankBwMaidenRequest = jest.fn();
    const wrongIntent = {
      ...parameters,
      executionIntentObject: { ...parameters.executionIntentObject, requestedAction: 'SOMETHING_ELSE' },
    };
    await expect(
      executeStdbankBwMaidenR7_7m({ parameters: wrongIntent, correlationId, config, request }),
    ).rejects.toThrow('executionIntentObject.requestedAction mismatch');
    expect(request).not.toHaveBeenCalled();
  });

  it('fails closed on a non-2xx recorder response', async () => {
    const request: StdbankBwMaidenRequest = jest.fn(async () => ({ status: 502, body: 'upstream error' }));
    await expect(
      executeStdbankBwMaidenR7_7m({ parameters, correlationId, config, request }),
    ).rejects.toThrow('Standard Bank manual-settlement recording failed with HTTP 502: upstream error');
  });

  it('fails closed when the recorder does not explicitly confirm recorded:true', async () => {
    const request: StdbankBwMaidenRequest = jest.fn(async () => ({
      status: 200,
      body: JSON.stringify({ success: true, recorded: false }),
    }));
    await expect(
      executeStdbankBwMaidenR7_7m({ parameters, correlationId, config, request }),
    ).rejects.toThrow('Standard Bank recorder response did not confirm the recording');
  });
});
