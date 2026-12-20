import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { parse, parseAllDocuments } from 'yaml';
import { executeThoriumEft, prepareThoriumEft, FNB_THORIUM_EFT_RUNBOOK_ID } from './fnbThoriumEftRunbook';

const now = new Date('2026-09-14T10:00:00Z');
const env = { FNB_QA_ACCOUNT_ID: '11119385' };
const parameters = { tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', amount: '12.34', currency: 'ZAR',
  destination: { name: 'TEST RECIPIENT', accountNumber: '22222222', branchCode: '250655' },
  sourceAccountSha256: createHash('sha256').update(env.FNB_QA_ACCOUNT_ID).digest('hex'),
  executionDate: '2026-09-14', creationDateTime: now.toISOString(), reference: 'TEST-THORIUM-001',
  idempotencyId: '22222222-2222-4222-8222-222222222222', causationId: '11111111-1111-4111-8111-111111111111',
  executionIntentObject: { runbookId: FNB_THORIUM_EFT_RUNBOOK_ID, requestedAction: 'FNB_THORIUM_EFT' } };

test('entry point is registered, dispatched and packaged separately from the R1 trial', () => {
  const root = path.resolve(__dirname, '../../..');
  const index = readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  expect(index).toContain('runbookId: FNB_THORIUM_EFT_RUNBOOK_ID,');
  expect(index).toContain("disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_THORIUM_EFT', true)");
  expect(index).toContain('result = await executeThoriumEft({ parameters, correlationId: corrId, persistence: executionStore });');
  const specification = parse(readFileSync(path.join(root, 'config/runbooks/RB-FNB-THORIUM-EFT-001.yaml'), 'utf8'));
  expect(specification.runbookId).toBe(FNB_THORIUM_EFT_RUNBOOK_ID);
  expect(specification.contract.r1TrialApprovalReusable).toBe(false);
  const deployment = parseAllDocuments(readFileSync(path.join(root, 'deploy/k8s/mcp-runbook-executor/deployment.yaml'), 'utf8'))
    .map(document => document.toJS())
    .find((document: { kind: string }) => document.kind === 'Deployment');
  const container = deployment.spec.template.spec.containers.find((entry: { name: string }) => entry.name === 'mcp-runbook-executor');
  expect(container.env).toEqual(expect.arrayContaining([
    { name: 'RUNBOOK_DISABLE_FNB_THORIUM_EFT', value: 'false' },
    { name: 'FNB_THORIUM_ALLOW_SEND', value: 'true' },
  ]));
  for (const dockerfile of ['Dockerfile', 'Dockerfile.r1-schema-overlay']) {
    expect(readFileSync(path.resolve(__dirname, '..', dockerfile), 'utf8')).toContain('COPY config/runbooks/RB-FNB-THORIUM-EFT-001.yaml');
  }
});

test.each(['0.01', '1.00', '12.34', '10000000.00'])('accepts variable exact ZAR amount %s and destination', amount => {
  const prepared = prepareThoriumEft({ ...parameters, amount }, env, now);
  const payload = JSON.parse(prepared.body);
  expect(payload.groupHeader.totalControlSum).toBe(Number(amount));
  expect(payload.paymentInformation[0].debtor.name).toBe('THORIUM QA');
  expect(payload.paymentInformation[0].creditTransferTransactionInformation[0]).toMatchObject({
    amount: { value: Number(amount), currency: 'ZAR' }, creditor: { name: parameters.destination.name },
    creditorAccount: { accountNumber: parameters.destination.accountNumber }, creditorAgent: { branchId: '250655' },
  });
});

test('accepts Standard Bank recipient metadata and preserves supplied interbank routing', () => {
  const destination = { bank: 'Standard Bank', name: 'BW Maiden', accountNumber: '33333333', branchCode: '123456' };
  const prepared = prepareThoriumEft({ ...parameters, destination }, env, now);
  const transaction = JSON.parse(prepared.body).paymentInformation[0].creditTransferTransactionInformation[0];
  expect(transaction.creditor).toEqual({ name: 'BW Maiden' });
  expect(transaction.creditorAccount.accountNumber).toBe(destination.accountNumber);
  expect(transaction.creditorAgent).toEqual({ branchId: destination.branchCode });
  expect(transaction.creditorAgent).not.toHaveProperty('bank');
  const changed = prepareThoriumEft({ ...parameters, destination: { ...destination, bank: 'FNB' } }, env, now);
  expect(changed.payloadSha256).toBe(prepared.payloadSha256);
  expect(changed.request.bindingSha256).not.toBe(prepared.request.bindingSha256);
});

test.each(['', '   ', 123, 'x'.repeat(101)])('rejects invalid supplied bank metadata %s', bank => {
  expect(() => prepareThoriumEft({ ...parameters, destination: { ...parameters.destination, bank } }, env, now)).toThrow();
});

test('omitting bank remains compatible and never infers one from a recipient name', () => {
  const prepared = prepareThoriumEft(parameters, env, now);
  expect(prepared.request.bindingSha256).toBe(prepared.payloadSha256);
});

test.each(['0.00', '-1.00', '1.001', '1e3', '01.00', '99999999999999.99', 1])('rejects invalid amount %s', amount => {
  expect(() => prepareThoriumEft({ ...parameters, amount }, env, now)).toThrow();
});

test('rejects source changes, destination defects and stale requests', () => {
  expect(() => prepareThoriumEft(parameters, { FNB_QA_ACCOUNT_ID: '33339385' }, now)).toThrow('signed reference');
  expect(() => prepareThoriumEft({ ...parameters, sourceAccount: '33339385' }, env, now)).toThrow();
  expect(() => prepareThoriumEft({ ...parameters, destination: { ...parameters.destination, branchCode: '' } }, env, now)).toThrow();
  expect(() => prepareThoriumEft(parameters, env, new Date('2026-09-14T11:00:00Z'))).toThrow('five minutes');
});

test('default validation does not submit and live send needs its own enablement', async () => {
  const request = jest.fn();
  const options = { parameters, correlationId: parameters.causationId, env, now, request };
  expect(await executeThoriumEft(options)).toMatchObject({ runbookId: FNB_THORIUM_EFT_RUNBOOK_ID,
    submissionAttempted: false, executionStatus: 'VALIDATED_NOT_SUBMITTED' });
  await expect(executeThoriumEft({ ...options, parameters: { ...parameters, execute: true },
    env: { ...env, FNB_R1_ALLOW_SEND: 'true' } })).rejects.toThrow('disabled');
  expect(request).not.toHaveBeenCalled();
});

test('uses shared claim and evidence persistence and never claims credit from HTTP success', async () => {
  const request = jest.fn().mockResolvedValueOnce(new Response(JSON.stringify({ access_token: 'test-only' })))
    .mockResolvedValueOnce(new Response('{}'));
  const persistence = { claimOperation: jest.fn().mockResolvedValue(true), putArtifact: jest.fn().mockResolvedValue('a'.repeat(64)) };
  const result = await executeThoriumEft({ parameters: { ...parameters, execute: true }, correlationId: parameters.causationId,
    env: { ...env, FNB_THORIUM_ALLOW_SEND: 'true', FNB_QA_CLIENT_ID: 'test-only', FNB_QA_CLIENT_SECRET: 'test-only' },
    now, request, persistence });
  expect(persistence.claimOperation).toHaveBeenCalledWith(expect.objectContaining({ runbookId: FNB_THORIUM_EFT_RUNBOOK_ID }));
  expect(request).toHaveBeenCalledTimes(2);
  expect(result).toMatchObject({ executionStatus: 'UNKNOWN', submissionAttempted: true, beneficiaryCreditConfirmed: false });
  expect(JSON.stringify(result)).not.toContain(parameters.destination.accountNumber);
});
