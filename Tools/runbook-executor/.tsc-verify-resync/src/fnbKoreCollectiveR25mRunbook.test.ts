import { createHmac } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {
  executeFnbKoreCollectiveR25m,
  FNB_KORE_COLLECTIVE_AMOUNT,
  FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
  FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID,
  FNB_KORE_COLLECTIVE_REFERENCE,
  FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
  FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
  FnbKoreCollectiveConfig,
  FnbKoreCollectiveRequest,
  mintFnbKoreCollectiveApiToken,
} from './fnbKoreCollectiveR25mRunbook';

const correlationId = '8e7d0c8d-60b5-43e8-9cab-6e067cac91df';
const parameters = {
  sourceVaultId: FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
  treasuryAccountId: FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
  corporateAccountId: FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
  amount: FNB_KORE_COLLECTIVE_AMOUNT,
  currency: 'ZAR',
  reference: FNB_KORE_COLLECTIVE_REFERENCE,
  executionIntentObject: {
    runbookId: FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID,
    requestedAction: 'EXECUTE_FNB_KORE_COLLECTIVE_R25M_INTERNAL_TRANSFER',
    verificationOnly: false,
  },
};
const config: FnbKoreCollectiveConfig = {
  apiBaseUrl: 'http://korenet-api.default.svc.cluster.local:8080',
  apiToken: 'test-token',
  allowedHosts: ['korenet-api.default.svc.cluster.local'],
  timeoutMs: 330000,
  jwtSigningKeyFile: '/not-used-with-test-token',
};

describe('executeFnbKoreCollectiveR25m', () => {
  it('mints a five-minute API token with the deployed issuer, audience and shared-key signature', () => {
    const token = mintFnbKoreCollectiveApiToken('test-shared-jwt-secret', 1_800_000_000);
    const [header, payload, signature] = token.split('.');
    expect(JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'))).toMatchObject({
      iss: 'korenet.cloud', aud: 'api.korenet.cloud', sub: 'mcp-runbook-executor',
      iat: 1_800_000_000, nbf: 1_800_000_000, exp: 1_800_000_300,
    });
    const expected = createHmac('sha256', 'test-shared-jwt-secret')
      .update(`${header}.${payload}`, 'ascii').digest('base64url');
    expect(signature).toBe(expected);
  });

  it('honors the API key normalizer base64 prefix', () => {
    const raw = 'base64-prefixed-secret';
    const encoded = Buffer.from(raw).toString('base64');
    expect(mintFnbKoreCollectiveApiToken(`base64:${encoded}`, 1_800_000_000))
      .toBe(mintFnbKoreCollectiveApiToken(raw, 1_800_000_000));
  });

  it('mints from the canonical mounted JWT file when no test token is injected', async () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'fnb-r25m-jwt-'));
    const secretFile = path.join(directory, 'KORENET_TENANT_PROVISIONING_SIGNING_KEY');
    fs.writeFileSync(secretFile, 'mounted-api-secret', { mode: 0o600 });
    const request: FnbKoreCollectiveRequest = jest.fn(async (_url, init) => {
      const token = String((init.headers as Record<string, string>).authorization).slice('Bearer '.length);
      const [header, payload, signature] = token.split('.');
      const expected = createHmac('sha256', 'mounted-api-secret')
        .update(`${header}.${payload}`, 'ascii').digest('base64url');
      expect(signature).toBe(expected);
      return {
        status: 200,
        body: JSON.stringify({
          success: true, status: 'COMPLETED', flowId: correlationId,
          leg1TransferId: 'FNB-L1', leg2TransferId: 'FNB-L2',
        }),
      };
    });
    try {
      await executeFnbKoreCollectiveR25m({
        parameters, correlationId, config: { ...config, apiToken: undefined, jwtSigningKeyFile: secretFile }, request,
      });
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });

  it('submits one account-bound two-leg flow and requires both acknowledgements', async () => {
    const request: FnbKoreCollectiveRequest = jest.fn(async () => ({
      status: 200,
      body: JSON.stringify({
        success: true, status: 'COMPLETED', flowId: correlationId,
        leg1TransferId: 'FNB-L1', leg2TransferId: 'FNB-L2',
      }),
    }));
    const result = await executeFnbKoreCollectiveR25m({ parameters, correlationId, config, request });
    expect(request).toHaveBeenCalledTimes(1);
    const [url, init] = (request as jest.Mock).mock.calls[0] as [URL, RequestInit];
    expect(url.pathname).toBe('/api/v1/fnb/treasury/execute-bound-flow');
    const body = JSON.parse(String(init.body));
    expect(body).toMatchObject({
      vaultId: FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
      expectedTreasuryAccountId: FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
      expectedCorporateAccountId: FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
      amount: 25000000,
      currency: 'ZAR',
      reference: FNB_KORE_COLLECTIVE_REFERENCE,
      idempotencyKey: correlationId,
    });
    expect(result).toMatchObject({ movementExecuted: true, leg1TransferId: 'FNB-L1', leg2TransferId: 'FNB-L2' });
  });

  it.each([
    ['sourceVaultId', 'OTHER'], ['treasuryAccountId', '11111111111'],
    ['corporateAccountId', '22222222222'], ['amount', '24999999.99'],
    ['currency', 'USD'], ['reference', 'OTHER'],
  ])('rejects %s drift before network access', async (name, value) => {
    const request = jest.fn();
    await expect(executeFnbKoreCollectiveR25m({
      parameters: { ...parameters, [name]: value }, correlationId, config, request,
    })).rejects.toThrow(`${name} must be`);
    expect(request).not.toHaveBeenCalled();
  });

  it('fails closed on a non-allowlisted endpoint or incomplete dual-leg response', async () => {
    await expect(executeFnbKoreCollectiveR25m({
      parameters, correlationId, config: { ...config, apiBaseUrl: 'https://attacker.example' }, request: jest.fn(),
    })).rejects.toThrow('not allowlisted');
    const incomplete: FnbKoreCollectiveRequest = async () => ({
      status: 200, body: JSON.stringify({ success: true, status: 'COMPLETED', flowId: correlationId, leg1TransferId: 'FNB-L1' }),
    });
    await expect(executeFnbKoreCollectiveR25m({ parameters, correlationId, config, request: incomplete }))
      .rejects.toThrow('leg2TransferId');
  });
});
