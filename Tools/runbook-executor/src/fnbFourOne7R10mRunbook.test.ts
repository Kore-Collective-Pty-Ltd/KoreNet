import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {
  executeFnbFourOne7R10m,
  FNB_BENEFICIARY_EVIDENCE_SHA256,
  FNB_FOURONE7_AMOUNT,
  FNB_FOURONE7_NOSTRO_ACCOUNT_ID,
  FNB_FOURONE7_R10M_RUNBOOK_ID,
  FNB_FOURONE7_SOURCE_VAULT_ID,
  FnbApiRequest,
  FnbFourOne7Config,
} from './fnbFourOne7R10mRunbook';

const account = ['63028', '735596'].join('');
const xml = `<Document><Amt Ccy="ZAR">10000000.00</Amt><CdtrAcct><Id>${account}</Id></CdtrAcct></Document>`;
const parameters = {
  sourceVaultId: FNB_FOURONE7_SOURCE_VAULT_ID,
  amount: FNB_FOURONE7_AMOUNT,
  currency: 'ZAR',
  uetr: '4d36e96e-e325-4a2a-8d20-1f27a51bb951',
  transactionId: 'TX-FNB-4ONE7-R10M-001',
  pain001Xml: xml,
  pain001Sha256: createHash('sha256').update(xml).digest('hex'),
  beneficiaryEvidenceSha256: FNB_BENEFICIARY_EVIDENCE_SHA256,
  executionIntentObject: {
    runbookId: FNB_FOURONE7_R10M_RUNBOOK_ID,
    requestedAction: 'SUBMIT_FNB_4ONE7_R10M_PAYMENT',
    verificationOnly: false,
  },
};
const config: FnbFourOne7Config = {
  apiBaseUrl: 'http://korenet-korenet-api.default.svc.cluster.local:8080',
  apiToken: 'test-token',
  allowedHosts: ['korenet-korenet-api.default.svc.cluster.local'],
  timeoutMs: 330000,
};

describe('executeFnbFourOne7R10m', () => {
  it('is registered for the verified FNB confirmation letter', () => {
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    const spec = fs.readFileSync(
      path.join(__dirname, '..', '..', '..', 'config', 'runbooks', 'rb-fnb-4one7-r10m-001.yaml'),
      'utf8',
    );

    expect(index).toContain("parseBooleanEnv('RUNBOOK_DISABLE_FNB_FOURONE7_R10M', false)");
    expect(spec).toContain('disabledByDefault: false');
    expect(spec).toContain('official_fnb_electronic_stamp_verification');
    expect(spec).toContain('technicalReference: D3--L-L20260831183753');
  });

  it('checks cleared balance then submits one UETR-idempotent instruction', async () => {
    const calls: Array<{ url: URL; init: RequestInit }> = [];
    const request: FnbApiRequest = async (url, init) => {
      calls.push({ url, init });
      return calls.length === 1
        ? { status: 200, body: `{"success":true,"vaultId":"${FNB_FOURONE7_SOURCE_VAULT_ID}","nostroAccountId":"${FNB_FOURONE7_NOSTRO_ACCOUNT_ID}","currentBalance":"500000000000.00","pendingAmount":"0.00","currency":"ZAR","status":"ACTIVE","isActive":true,"isReconciled":true}` }
        : { status: 200, body: '{"success":true,"fnbPaymentId":"FNB-123","status":"SUBMITTED"}' };
    };

    const result = await executeFnbFourOne7R10m({
      parameters, correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request,
    });

    expect(calls).toHaveLength(2);
    expect(calls[0].url.pathname).toContain('/api/institutional/vaults/');
    expect(calls[0].url.searchParams.get('nostroAccountId')).toBe(FNB_FOURONE7_NOSTRO_ACCOUNT_ID);
    const payload = JSON.parse(String(calls[1].init.body)) as Record<string, unknown>;
    expect(payload['idempotencyKey']).toBe(parameters.uetr);
    expect(payload['orderingAccountId']).toBe(FNB_FOURONE7_NOSTRO_ACCOUNT_ID);
    // The API cannot reserve the funds without knowing the vault.
    expect(payload['sourceVaultId']).toBe(FNB_FOURONE7_SOURCE_VAULT_ID);
    expect(payload['amount']).toBe(FNB_FOURONE7_AMOUNT);
    expect(payload['currency']).toBe('ZAR');
    expect(result.bankInstructionSent).toBe(true);
    expect(result.bankPaymentId).toBe('FNB-123');
  });

  it('rejects wrong source, amount, evidence, XML hash and beneficiary before network access', async () => {
    const request = jest.fn();
    await expect(executeFnbFourOne7R10m({ parameters: { ...parameters, sourceVaultId: 'OTHER' }, correlationId: '17c8b575-d6cc-4bcc-b6fc-3ce80b9e1be8', config, request })).rejects.toThrow('sourceVaultId must be');
    await expect(executeFnbFourOne7R10m({ parameters: { ...parameters, amount: '9999999.99' }, correlationId: '874f38ae-01b1-4e5e-8480-c0b17f69ec56', config, request })).rejects.toThrow('amount must be');
    await expect(executeFnbFourOne7R10m({ parameters: { ...parameters, beneficiaryEvidenceSha256: 'a'.repeat(64) }, correlationId: 'da11b9bd-57df-4b68-8d2c-c51506bb1b95', config, request })).rejects.toThrow('verified FNB PDF');
    await expect(executeFnbFourOne7R10m({ parameters: { ...parameters, pain001Sha256: 'b'.repeat(64) }, correlationId: 'b4d2811d-8b4d-447b-8803-21ac87dfa86f', config, request })).rejects.toThrow('does not match pain001Xml');
    const wrongXml = xml.replace(account, '12345678901');
    await expect(executeFnbFourOne7R10m({ parameters: { ...parameters, pain001Xml: wrongXml, pain001Sha256: createHash('sha256').update(wrongXml).digest('hex') }, correlationId: 'c4e2aaee-d74a-49b1-a8be-2dfd757bf934', config, request })).rejects.toThrow('beneficiary account');
    expect(request).not.toHaveBeenCalled();
  });

  it('fails closed on insufficient balance, non-allowlisted API, or missing bank acknowledgment', async () => {
    const lowBalance: FnbApiRequest = async () => ({ status: 200, body: `{"success":true,"vaultId":"${FNB_FOURONE7_SOURCE_VAULT_ID}","nostroAccountId":"${FNB_FOURONE7_NOSTRO_ACCOUNT_ID}","currentBalance":"9999999.99","currency":"ZAR","status":"ACTIVE","isActive":true,"isReconciled":true}` });
    await expect(executeFnbFourOne7R10m({ parameters, correlationId: '8389a25e-4f54-4568-9dbe-1d0c9c451570', config, request: lowBalance })).rejects.toThrow('insufficient');
    await expect(executeFnbFourOne7R10m({ parameters, correlationId: '8259d12f-67cd-401a-95c6-758c4d578a1f', config: { ...config, apiBaseUrl: 'https://attacker.example' }, request: jest.fn() })).rejects.toThrow('not in FNB_FOURONE7_ALLOWED_HOSTS');
    let count = 0;
    const noAck: FnbApiRequest = async () => ++count === 1
      ? { status: 200, body: `{"success":true,"vaultId":"${FNB_FOURONE7_SOURCE_VAULT_ID}","nostroAccountId":"${FNB_FOURONE7_NOSTRO_ACCOUNT_ID}","currentBalance":"500000000000.00","currency":"ZAR","status":"ACTIVE","isActive":true,"isReconciled":true}` }
      : { status: 200, body: '{"success":true,"status":"SUBMITTED"}' };
    await expect(executeFnbFourOne7R10m({ parameters, correlationId: 'b78475d6-81e7-412a-a034-7abf57ec53cb', config, request: noAck })).rejects.toThrow('fnbPaymentId');
  });

  it('rejects non-ZAR, inactive, or unreconciled authoritative nostro status', async () => {
    const invalidStatuses = [
      { currency: 'USD', status: 'ACTIVE', isActive: true, isReconciled: true },
      { currency: 'ZAR', status: 'INACTIVE', isActive: false, isReconciled: true },
      { currency: 'ZAR', status: 'ACTIVE', isActive: true, isReconciled: false },
    ];

    for (const status of invalidStatuses) {
      const request: FnbApiRequest = async () => ({
        status: 200,
        body: JSON.stringify({
          success: true,
          vaultId: FNB_FOURONE7_SOURCE_VAULT_ID,
          nostroAccountId: FNB_FOURONE7_NOSTRO_ACCOUNT_ID,
          currentBalance: '500000000000.00',
          ...status,
        }),
      });
      await expect(executeFnbFourOne7R10m({
        parameters,
        correlationId: '4f57d31b-1a9e-4d59-8ce2-069566bed5ca',
        config,
        request,
      })).rejects.toThrow('not active and reconciled ZAR');
    }
  });
});
