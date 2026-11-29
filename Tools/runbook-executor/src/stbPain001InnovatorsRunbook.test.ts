import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  executeStbPain001Innovators,
  STB_H2H_TENANT,
  STB_PAIN001_INNOVATORS_RUNBOOK_ID,
} from './stbPain001InnovatorsRunbook';
import type { H2hTransportConfig, HttpsRequest } from './h2hTransport';

describe('RB-STB-PAIN001-INNOVATORS-2720M-ZAR-001 registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');

  const registration = (() => {
    const start = source.indexOf('runbookId: STB_PAIN001_INNOVATORS_RUNBOOK_ID');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('\n  },', start);
    expect(end).toBeGreaterThan(start);
    return source.slice(start, end);
  })();

  it('is registered executable and armed-ready under the full Tier-2 gate', () => {
    expect(registration).toContain("disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_STB_PAIN001_INNOVATORS', false)");
    expect(registration).toContain('executable: true');
    expect(registration).toContain('directExecutionSupported: true');
    expect(registration).toContain("executionPath: 'in-process-mtls-oauth-h2h'");
    expect(registration).toContain('movesMoney: true');
    expect(registration).toContain("risk: 'CRITICAL'");
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");
  });

  it('is dispatched to the in-process H2H submit handler', () => {
    expect(source).toContain(`runbookId === STB_PAIN001_INNOVATORS_RUNBOOK_ID`);
    expect(source).toContain('result = await executeStbPain001Innovators({');
  });

  it('keeps the spec armed with the rail arm flag and endpoint enforced fail-closed', () => {
    const spec = readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'runbooks', 'rb-stb-pain001-innovators-2720m-zar-001.yaml'),
      'utf8'
    );
    expect(spec).toContain('status: EXECUTABLE');
    expect(spec).toContain('implementationStatus: ARMED_PENDING_BANK_ENDPOINT_AND_TRANSPORT');
    expect(spec).toContain('amount: "2720007000.00"');
    expect(spec).toContain('dualControlRequired: true');
  });
});

describe('executeStbPain001Innovators', () => {
  const pain001Xml = '<pain.001>innovators</pain.001>';
  const { createHash } = jest.requireActual<typeof import('node:crypto')>('node:crypto');
  const sha = (text: string) => createHash('sha256').update(text, 'utf8').digest('hex');
  const parameters: Record<string, unknown> = {
    tenant: STB_H2H_TENANT,
    uetr: 'b2a4c6d8-1e3f-4a5b-8c7d-9e0f1a2b3c4d',
    endToEndId: 'E2E-STB-INNOVATORS-001',
    messageId: 'MSG-STB-INNOVATORS-001',
    amount: '2720007000.00',
    currency: 'ZAR',
    requestedExecutionDate: '2026-12-01',
    debtorAccount: 'TREASURY-STB-ZAR-001',
    creditorAccount: '020739273',
    contractSha256: sha('contract'),
    invoiceSha256: sha('invoice'),
    pain001Xml,
    pain001Sha256: sha(pain001Xml),
    executionIntentObject: {
      runbookId: STB_PAIN001_INNOVATORS_RUNBOOK_ID,
      requestedAction: 'SUBMIT_STB_PAIN001_INNOVATORS',
      verificationOnly: false,
    },
  };
  const config: H2hTransportConfig = {
    envPrefix: 'STANDARD_BANK_H2H_',
    apiBaseUrl: 'https://h2h.standardbank.example',
    tokenEndpoint: 'https://h2h.standardbank.example/oauth/token',
    paymentPath: '/host-to-host/iso20022/pain001',
    scope: 'payments accounts host_to_host',
    clientId: 'stb-client-id',
    clientSecret: 'stb-client-secret',
    apiKey: 'stb-api-key',
    armed: true,
    trustedTopology: false,
    transportCertificatePfxBase64: Buffer.from('pfx').toString('base64'),
    allowedHosts: ['h2h.standardbank.example'],
    timeoutMs: 30000,
  };

  const okRequest: HttpsRequest = async (input) => {
    if (input.url.pathname.endsWith('/oauth/token')) {
      return { statusCode: 200, body: JSON.stringify({ access_token: 'tok' }) };
    }
    return { statusCode: 200, body: JSON.stringify({ paymentId: 'STB-PMT-1', status: 'ACCP' }) };
  };

  it('submits pain.001 and returns SUBMITTED_PENDING_BANK_STATUS', async () => {
    const result = await executeStbPain001Innovators({ parameters, correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request: okRequest });
    expect(result.bankInstructionSent).toBe(true);
    expect(result.executionStatus).toBe('SUBMITTED_PENDING_BANK_STATUS');
    expect(result.bankPaymentId).toBe('STB-PMT-1');
    expect(result.bankStatus).toBe('ACCP');
  });

  it('rejects any creditor account other than the on-us Innovators account', async () => {
    await expect(executeStbPain001Innovators({ parameters: { ...parameters, creditorAccount: '020739998' }, correlationId: '17c8b575-d6cc-4bcc-b6fc-3ce80b9e1be8', config, request: okRequest }))
      .rejects.toThrow('creditorAccount must equal 020739273');
  });

  it('rejects any amount other than the fixed ZAR 2,720,007,000.00', async () => {
    await expect(executeStbPain001Innovators({ parameters: { ...parameters, amount: '2720007000.01' }, correlationId: '874f38ae-01b1-4e5e-8480-c0b17f69ec56', config, request: okRequest }))
      .rejects.toThrow('amount must equal 2720007000.00 exactly');
  });

  it('rejects a pain001Sha256 that does not match pain001Xml', async () => {
    await expect(executeStbPain001Innovators({ parameters: { ...parameters, pain001Sha256: 'b'.repeat(64) }, correlationId: 'b4d2811d-8b4d-447b-8803-21ac87dfa86f', config, request: okRequest }))
      .rejects.toThrow('does not match pain001Xml');
  });

  it('fails closed when the bank acknowledgement carries no paymentId', async () => {
    const noPaymentId: HttpsRequest = async (input) => (
      input.url.pathname.endsWith('/oauth/token')
        ? { statusCode: 200, body: JSON.stringify({ access_token: 'tok' }) }
        : { statusCode: 200, body: JSON.stringify({ status: 'ACCP' }) }
    );
    await expect(executeStbPain001Innovators({ parameters, correlationId: 'c4e2aaee-d74a-49b1-a8be-2dfd757bf934', config, request: noPaymentId }))
      .rejects.toThrow('paymentId');
  });
});
