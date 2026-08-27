import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {
  executeStandardBankDirectorsSalary,
  STANDARD_BANK_DIRECTORS_SALARY_RUNBOOK_ID,
  StandardBankApiRequest,
  StandardBankDirectorsSalaryConfig,
} from './standardBankDirectorsSalaryRunbook';

const uetr = '4d36e96e-e325-4a2a-8d20-1f27a51bb951';
const messageId = 'MSG-SBZA-DIRECTORS-9530500';
const transactionId = 'SBZA-DIRECTORS-9530500-20260826';
const orderingAccountId = 'SBZA-TREASURY-APPROVED-001';
const pain001Xml = `<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"><CstmrCdtTrfInitn>
<GrpHdr><MsgId>${messageId}</MsgId></GrpHdr><PmtInf>
<DbtrAcct><Id><Othr><Id>${orderingAccountId}</Id></Othr></Id></DbtrAcct>
<CdtTrfTxInf><PmtId><EndToEndId>${transactionId}</EndToEndId><UETR>${uetr}</UETR></PmtId>
<Amt><InstdAmt Ccy="ZAR">9530500.00</InstdAmt></Amt>
<CdtrAgt><FinInstnId><BICFI>SBZAZAJJ</BICFI></FinInstnId></CdtrAgt>
<CdtrAcct><Id><Othr><Id>10277185279</Id></Othr></Id></CdtrAcct>
</CdtTrfTxInf></PmtInf></CstmrCdtTrfInitn></Document>`;

const parameters = {
  amount: '9530500.00',
  currency: 'ZAR',
  beneficiaryAccount: '10277185279',
  beneficiaryBic: 'SBZAZAJJ',
  sourceVaultId: 'VAULT-SBZA-DIRECTORS-001',
  orderingAccountId,
  bankAuthorizationReference: 'SBZA-AUTH-20260826-001',
  bankAuthorizationSha256: 'a'.repeat(64),
  sourceBalanceEvidenceSha256: 'b'.repeat(64),
  uetr,
  koreId: 'KORE-SBZA-DIRECTORS-9530500',
  transactionId,
  messageId,
  pain001Xml,
  pain001Sha256: createHash('sha256').update(pain001Xml).digest('hex'),
  executionIntentObject: {
    runbookId: STANDARD_BANK_DIRECTORS_SALARY_RUNBOOK_ID,
    requestedAction: 'SUBMIT_STANDARD_BANK_DIRECTORS_SALARY',
    movesMoney: true,
  },
};

const config: StandardBankDirectorsSalaryConfig = {
  apiBaseUrl: 'https://api.korenet.example',
  bearerToken: 'test-token',
  allowedHosts: ['api.korenet.example'],
  approvedSourceVaultId: 'VAULT-SBZA-DIRECTORS-001',
  approvedOrderingAccountId: orderingAccountId,
  timeoutMs: 30000,
};

describe('executeStandardBankDirectorsSalary', () => {
  it('submits exactly one hash-bound instruction and reports pending bank status', async () => {
    const calls: Parameters<StandardBankApiRequest>[0][] = [];
    const request: StandardBankApiRequest = async (input) => {
      calls.push(input);
      return {
        statusCode: 200,
        body: JSON.stringify({
          success: true,
          standardBankPaymentId: 'SBZA-PAYMENT-123',
          status: 'SUBMITTED',
        }),
      };
    };
    const result = await executeStandardBankDirectorsSalary({
      parameters,
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86',
      config,
      request,
    });

    expect(calls).toHaveLength(1);
    expect(calls[0].headers['x-idempotency-key']).toBe(uetr);
    expect(calls[0].headers.authorization).toBe('Bearer test-token');
    expect(JSON.parse(calls[0].body)).toMatchObject({
      amount: 9530500,
      beneficiaryAccount: '10277185279',
      paymentType: 'INTRA',
    });
    expect(result.bankPaymentId).toBe('SBZA-PAYMENT-123');
    expect(result.executionStatus).toBe('SUBMITTED_PENDING_BANK_STATUS');
    expect(result.movementExecuted).toBe(false);
  });

  it('rejects amount, beneficiary, source vault, and XML mismatches before network access', async () => {
    const request = jest.fn();
    await expect(executeStandardBankDirectorsSalary({
      parameters: { ...parameters, amount: '9500000.00' },
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request,
    })).rejects.toThrow('exactly 9530500.00');
    await expect(executeStandardBankDirectorsSalary({
      parameters: { ...parameters, beneficiaryAccount: '00000000000' },
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request,
    })).rejects.toThrow('approved Standard Bank account');
    await expect(executeStandardBankDirectorsSalary({
      parameters: { ...parameters, sourceVaultId: 'OTHER-VAULT' },
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request,
    })).rejects.toThrow('sourceVaultId is not approved');
    await expect(executeStandardBankDirectorsSalary({
      parameters: { ...parameters, pain001Xml: pain001Xml.replace('9530500.00', '9530500.01'), pain001Sha256: createHash('sha256').update(pain001Xml.replace('9530500.00', '9530500.01')).digest('hex') },
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86', config, request,
    })).rejects.toThrow('does not match ZAR 9,530,500.00');
    expect(request).not.toHaveBeenCalled();
  });

  it('rejects non-HTTPS and non-allowlisted API endpoints', async () => {
    await expect(executeStandardBankDirectorsSalary({
      parameters,
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86',
      config: { ...config, apiBaseUrl: 'http://api.korenet.example' },
      request: jest.fn(),
    })).rejects.toThrow('must use HTTPS');
    await expect(executeStandardBankDirectorsSalary({
      parameters,
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86',
      config: { ...config, apiBaseUrl: 'https://attacker.example' },
      request: jest.fn(),
    })).rejects.toThrow('not allowlisted');
  });

  it('fails when the API does not return a bank payment identifier', async () => {
    const request: StandardBankApiRequest = async () => ({
      statusCode: 200,
      body: '{"success":true,"status":"SUBMITTED"}',
    });
    await expect(executeStandardBankDirectorsSalary({
      parameters,
      correlationId: '5cd9cb3b-f772-4459-b183-1fca1d964d86',
      config,
      request,
    })).rejects.toThrow('standardBankPaymentId');
  });

  it('is registered as an implemented, disabled-by-default Tier-2 submission path', () => {
    const repoRoot = path.resolve(__dirname, '../../..');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    const spec = fs.readFileSync(
      path.join(repoRoot, 'config/runbooks/rb-standard-bank-directors-salary-9530500-20260626.yaml'),
      'utf8'
    );
    const deployment = fs.readFileSync(
      path.join(repoRoot, 'deploy/k8s/mcp-runbook-executor/deployment.yaml'),
      'utf8'
    );
    const secretProvider = fs.readFileSync(
      path.join(repoRoot, 'deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml'),
      'utf8'
    );

    expect(index).toContain("parseBooleanEnv('RUNBOOK_DISABLE_STANDARD_BANK_DIRECTORS_SALARY', true)");
    expect(index).toContain('result = await executeStandardBankDirectorsSalary({');
    expect(index).toContain("executionPath: 'in-process-standard-bank-h2h'");
    expect(index).toContain('directExecutionSupported: true');
    expect(index).not.toContain(
      "['RB-STANDARD-BANK-DIRECTORS-SALARY-9530500-20260626', 'Standard Bank Directors Salary'"
    );
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('signedApprovalEnvelopeRequired: true');
    expect(spec).toContain('disabledByDefault: true');
    expect(spec).toContain('submissionIsNotSettlement: true');
    expect(spec).toContain('automatic retry after ambiguous outcome');
    expect(deployment).toContain('RUNBOOK_DISABLE_STANDARD_BANK_DIRECTORS_SALARY');
    expect(deployment).toContain('STANDARD_BANK_DIRECTORS_SALARY_API_TOKEN');
    expect(deployment).toContain('KORENET-MASTER-SETTLEMENT-VAULT');
    expect(deployment).toContain('STANDARD-BANK-TREASURY-ZAR-001');
    expect(secretProvider).toContain('objectName: KORENET-PROD-TOKEN');
    expect(secretProvider).toContain('secretName: runbook-executor-korenet-api');
  });
});