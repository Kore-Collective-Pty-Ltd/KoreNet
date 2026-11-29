import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID,
  CAPITEC_H2H_TENANT,
  executeCapitecH2HPain001,
} from './capitecH2HPain001Runbook';
import type { H2hTransportConfig, HttpsRequest } from './h2hTransport';

describe('RB-CAPITEC-H2H-PAIN001-TEST-001 registration', () => {
  const runbookId = CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID;
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');

  const registration = (() => {
    const start = source.indexOf('runbookId: CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('\n  },', start);
    expect(end).toBeGreaterThan(start);
    return source.slice(start, end);
  })();

  it('is registered executable and armed-ready under the full Tier-2 gate', () => {
    expect(registration).toContain("disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CAPITEC_H2H_PAIN001_TEST', false)");
    expect(registration).toContain('executable: true');
    expect(registration).toContain('directExecutionSupported: true');
    expect(registration).toContain("executionPath: 'in-process-mtls-oauth-h2h'");
    expect(registration).toContain('movesMoney: true');
    expect(registration).toContain("risk: 'CRITICAL'");
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");
  });

  it('is dispatched to the in-process H2H submit handler', () => {
    expect(source).toContain(`runbookId === CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID`);
    expect(source).toContain('result = await executeCapitecH2HPain001({');
  });

  it('keeps the spec armed with bank-supplied inputs still enforced fail-closed', () => {
    const spec = readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'runbooks', 'rb-capitec-h2h-pain001-test-001.yaml'),
      'utf8'
    );
    expect(spec).toContain('status: EXECUTABLE');
    expect(spec).toContain('implementationStatus: ARMED_PENDING_BANK_CREDENTIALS_AND_ENDPOINT');
    expect(spec).toContain('amount: "1000.00"');
    expect(spec).toContain('A test payment is still a payment.');
  });
});

describe('executeCapitecH2HPain001', () => {
  const pain001Xml = '<pain.001>test</pain.001>';
  const { createHash } = jest.requireActual<typeof import('node:crypto')>('node:crypto');
  const parameters: Record<string, unknown> = {
    tenant: CAPITEC_H2H_TENANT,
    uetr: 'd7f9b0e1-3c4a-4f5e-9a8b-7c6d5e4f3a2b',
    endToEndId: 'E2E-CAPITEC-TEST-001',
    messageId: 'MSG-CAPITEC-TEST-001',
    amount: '1000.00',
    currency: 'ZAR',
    requestedExecutionDate: '2026-12-01',
    debtorAccount: '1560706447',
    creditorAccount: 'KORE-COLLECTIVE-001',
    pain001Xml,
    pain001Sha256: createHash('sha256').update(pain001Xml, 'utf8').digest('hex'),
    executionIntentObject: {
      runbookId: CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID,
      requestedAction: 'SUBMIT_CAPITEC_H2H_PAIN001_TEST',
      verificationOnly: false,
    },
  };
  const config: H2hTransportConfig = {
    envPrefix: 'CAPITEC_H2H_',
    apiBaseUrl: 'https://api.capitecbank.example',
    tokenEndpoint: 'https://api.capitecbank.example/oauth/token',
    paymentPath: '/h2h/pain001',
    scope: 'payments host_to_host',
    clientId: 'capitec-client-id',
    clientSecret: 'capitec-client-secret',
    apiKey: 'capitec-api-key',
    armed: true,
    trustedTopology: false,
    transportCertificatePfxBase64: Buffer.from('pfx').toString('base64'),
    allowedHosts: ['api.capitecbank.example'],
    timeoutMs: 30000,
  };

  const okRequest: HttpsRequest = async (input) => {
    if (input.url.pathname.endsWith('/oauth/token')) {
      return { statusCode: 200, body: JSON.stringify({ access_token: 'tok' }) };
    }
    return { statusCode: 200, body: JSON.stringify({ paymentId: 'CAPITEC-PMT-1', status: 'ACCP' }) };
  };

  it('submits pain.001 and returns SUBMITTED_PENDING_BANK_STATUS', async () => {
    const result = await executeCapitecH2HPain001({ parameters, correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request: okRequest });
    expect(result.bankInstructionSent).toBe(true);
    expect(result.executionStatus).toBe('SUBMITTED_PENDING_BANK_STATUS');
    expect(result.bankPaymentId).toBe('CAPITEC-PMT-1');
    expect(result.bankStatus).toBe('ACCP');
  });

  it('rejects a tenant other than capitec@korenet.cloud', async () => {
    await expect(executeCapitecH2HPain001({ parameters: { ...parameters, tenant: 'other@korenet.cloud' }, correlationId: '17c8b575-d6cc-4bcc-b6fc-3ce80b9e1be8', config, request: okRequest }))
      .rejects.toThrow(`tenant must be ${CAPITEC_H2H_TENANT}`);
  });

  it('rejects any amount other than the fixed ZAR 1,000 test amount', async () => {
    await expect(executeCapitecH2HPain001({ parameters: { ...parameters, amount: '1000.01' }, correlationId: '874f38ae-01b1-4e5e-8480-c0b17f69ec56', config, request: okRequest }))
      .rejects.toThrow('amount must equal 1000.00 exactly');
  });

  it('rejects a pain001Sha256 that does not match pain001Xml', async () => {
    await expect(executeCapitecH2HPain001({ parameters: { ...parameters, pain001Sha256: 'a'.repeat(64) }, correlationId: 'b4d2811d-8b4d-447b-8803-21ac87dfa86f', config, request: okRequest }))
      .rejects.toThrow('does not match pain001Xml');
  });

  it('fails closed when the bank acknowledgement carries no paymentId', async () => {
    const noPaymentId: HttpsRequest = async (input) => (
      input.url.pathname.endsWith('/oauth/token')
        ? { statusCode: 200, body: JSON.stringify({ access_token: 'tok' }) }
        : { statusCode: 200, body: JSON.stringify({ status: 'ACCP' }) }
    );
    await expect(executeCapitecH2HPain001({ parameters, correlationId: 'c4e2aaee-d74a-49b1-a8be-2dfd757bf934', config, request: noPaymentId }))
      .rejects.toThrow('paymentId');
  });
});
