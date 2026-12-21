import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {
  BOFA_PROLOGIS_H2H_RUNBOOK_ID, BOFA_PROLOGIS_TENANT, BofAPrologisH2HConfig,
  executeBofAPrologisH2H, HttpsRequest,
} from './bofaPrologisH2HRunbook';

const xml = '<Document><UETR>4d36e96e-e325-4a2a-8d20-1f27a51bb951</UETR></Document>';
const parameters = {
  tenant: BOFA_PROLOGIS_TENANT, uetr: '4d36e96e-e325-4a2a-8d20-1f27a51bb951',
  messageId: 'MSG-BOFA-PROLOGIS-001', amount: '100.00', currency: 'USD',
  sourceVaultId: 'VAULT-PROLOGIS-001', pacs008Xml: xml,
  pacs008Sha256: createHash('sha256').update(xml).digest('hex'),
  executionIntentObject: { runbookId: BOFA_PROLOGIS_H2H_RUNBOOK_ID, requestedAction: 'SUBMIT_BOFA_PROLOGIS_H2H_PAYMENT' },
};
const config: BofAPrologisH2HConfig = {
  apiBaseUrl: 'https://api.bankofamerica.example', tokenEndpoint: 'https://oauth.bankofamerica.example/token',
  paymentPath: '/cashpro/v1/payments', scope: 'payments host_to_host', clientId: 'client-id',
  clientSecret: 'client-secret', apiKey: 'api-key',
  transportCertificatePfxBase64: Buffer.from('test-pfx').toString('base64'),
  transportCertificatePassword: 'password', allowedHosts: ['api.bankofamerica.example', 'oauth.bankofamerica.example'],
  timeoutMs: 30000,
};

describe('executeBofAPrologisH2H', () => {
  it('acquires OAuth over mTLS and submits exactly one idempotent instruction', async () => {
    const calls: Parameters<HttpsRequest>[0][] = [];
    const request: HttpsRequest = async (input) => {
      calls.push(input);
      return calls.length === 1
        ? { statusCode: 200, body: '{"access_token":"token-1"}' }
        : { statusCode: 202, body: '{"paymentId":"BOFA-123","status":"ACCEPTED"}' };
    };
    const result = await executeBofAPrologisH2H({ parameters, correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request });
    expect(calls).toHaveLength(2);
    expect(calls[0].pfx.toString()).toBe('test-pfx');
    expect(calls[1].headers.authorization).toBe('Bearer token-1');
    expect(calls[1].headers['x-idempotency-key']).toBe(parameters.uetr);
    expect(result.bankInstructionSent).toBe(true);
    expect(result.paymentOrSettlementTriggered).toBe(true);
    expect(result.movementExecuted).toBe(false);
    expect(result.bankPaymentId).toBe('BOFA-123');
  });

  it('rejects a different tenant and hash mismatch before network access', async () => {
    const request = jest.fn();
    await expect(executeBofAPrologisH2H({ parameters: { ...parameters, tenant: 'other@korenet.cloud' }, correlationId: '17c8b575-d6cc-4bcc-b6fc-3ce80b9e1be8', config, request })).rejects.toThrow(`tenant must be ${BOFA_PROLOGIS_TENANT}`);
    await expect(executeBofAPrologisH2H({ parameters: { ...parameters, pacs008Sha256: 'a'.repeat(64) }, correlationId: '874f38ae-01b1-4e5e-8480-c0b17f69ec56', config, request })).rejects.toThrow('does not match pacs008Xml');
    expect(request).not.toHaveBeenCalled();
  });

  it('rejects non-HTTPS and non-allowlisted endpoints', async () => {
    await expect(executeBofAPrologisH2H({ parameters, correlationId: 'da11b9bd-57df-4b68-8d2c-c51506bb1b95', config: { ...config, tokenEndpoint: 'http://oauth.bankofamerica.example/token' }, request: jest.fn() })).rejects.toThrow('must use HTTPS');
    await expect(executeBofAPrologisH2H({ parameters, correlationId: 'b4d2811d-8b4d-447b-8803-21ac87dfa86f', config: { ...config, apiBaseUrl: 'https://attacker.example' }, request: jest.fn() })).rejects.toThrow('not in BOFA_PROLOGIS_H2H_ALLOWED_HOSTS');
  });

  it('fails when BofA does not return a payment acknowledgment', async () => {
    let count = 0;
    const request: HttpsRequest = async () => ++count === 1
      ? { statusCode: 200, body: '{"access_token":"token-1"}' }
      : { statusCode: 202, body: '{"status":"ACCEPTED"}' };
    await expect(executeBofAPrologisH2H({ parameters, correlationId: 'c4e2aaee-d74a-49b1-a8be-2dfd757bf934', config, request })).rejects.toThrow('paymentId');
  });

  it('is registered as a disabled-by-default Tier-2 submit path with complete deployment wiring', () => {
    const repoRoot = path.resolve(__dirname, '../../..');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    const spec = fs.readFileSync(path.join(repoRoot, 'config/runbooks/rb-bofa-prologis-h2h-submit-001.yaml'), 'utf8');
    const secretProvider = fs.readFileSync(path.join(repoRoot, 'deploy/k8s/mcp-runbook-executor/bofa-prologis-h2h-secretproviderclass.yaml'), 'utf8');
    const deploymentPatch = fs.readFileSync(path.join(repoRoot, 'deploy/k8s/mcp-runbook-executor/bofa-prologis-h2h-deployment-patch.yaml'), 'utf8');

    expect(index).toContain("parseBooleanEnv('RUNBOOK_DISABLE_BOFA_PROLOGIS_H2H_SUBMIT', true)");
    expect(index).toContain("movesMoney: true");
    expect(index).toContain("directExecutionSupported: true");
    expect(index).toContain('result = await executeBofAPrologisH2H({');
    expect(spec).toContain(`runbookId: ${BOFA_PROLOGIS_H2H_RUNBOOK_ID}`);
    expect(spec).toContain('signedApprovalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('mutualTlsRequired: true');
    expect(secretProvider).toContain('BOFA-PROLOGIS-H2H-TRANSPORT-CERT-PFX');
    expect(secretProvider).toContain('BOFA-PROLOGIS-H2H-CLIENT-SECRET');
    expect(secretProvider).toContain('objectName: BOFA-PROLOGIS-API-KEY');
    expect(deploymentPatch).toContain('RUNBOOK_DISABLE_BOFA_PROLOGIS_H2H_SUBMIT');
    expect(deploymentPatch).toContain('api.bankofamerica.com,oauth.bankofamerica.com');
  });
});