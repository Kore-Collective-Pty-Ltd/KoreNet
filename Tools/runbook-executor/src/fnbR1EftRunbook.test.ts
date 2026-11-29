import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { mkdtemp, writeFile, readdir, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { executeFnbR1Eft, FNB_R1_EFT_RUNBOOK_ID, prepareFnbR1Eft, prepareFnbR1Parameters, prepareFnbR1BindingFromSpec } from './fnbR1EftRunbook';
import type { ExecutorPersistence } from './executorPersistence';
import { parse, parseAllDocuments } from 'yaml';
import { executePersistedFnbR1 } from './fnbR1PersistedExecution';

const now = new Date('2026-09-13T12:00:00Z');
const binding = {
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', environment: 'QA',
  sourceAccount: '11111111', sourceName: 'TEST SOURCE', beneficiaryAccount: '22226273',
  beneficiaryName: 'BW Maiden', creditorBranchId: '123456', initiatingPartyBIC: 'TESTZAJJ',
  executionDate: '2026-09-29', complianceEvidenceSha256: 'a'.repeat(64),
  sourceAuthorityEvidenceSha256: 'b'.repeat(64), beneficiaryEvidenceSha256: 'c'.repeat(64),
  executionDateEvidenceSha256: 'd'.repeat(64), validUntil: '2026-09-13T13:00:00Z',
  paymentBacking: {
    tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', paymentKoreId: 'TEST-PAYMENT-KOREID',
    masterVaultId: 'TEST-MASTER', escrowVaultId: 'TEST-ESCROW', insuranceVaultId: 'TEST-INSURANCE',
    currency: 'ZAR', evidenceSha256: 'e'.repeat(64),
  },
};
const bindingJson = JSON.stringify(binding);
const parameters = {
  amount: '1.00', currency: 'ZAR', environment: 'QA', tenantId: binding.tenantId,
  causationId: '11111111-1111-4111-8111-111111111111',
  bindingSha256: createHash('sha256').update(bindingJson).digest('hex'),
  reference: 'TEST-R1-001', idempotencyId: '22222222-2222-4222-8222-222222222222',
  creationDateTime: now.toISOString(),
  executionIntentObject: { runbookId: FNB_R1_EFT_RUNBOOK_ID, requestedAction: 'FNB_R1_EFT_TRIAL' },
};

describe('R1-only durable dispatch adapter', () => {
  const setup = () => {
    const persistence = { assertReady: jest.fn().mockResolvedValue(undefined),
      claim: jest.fn().mockResolvedValue(true), finish: jest.fn().mockResolvedValue(undefined),
      claimOperation: jest.fn(), putArtifact: jest.fn() };
    const execute = jest.fn().mockResolvedValue({
      status: 'COMPLETED', runbookId: FNB_R1_EFT_RUNBOOK_ID, correlationId: parameters.causationId,
      executedAt: now.toISOString(), executionStatus: 'VALIDATED_NOT_SUBMITTED', submissionAttempted: false,
      movementExecuted: false, beneficiaryCreditConfirmed: false, environment: 'QA', payloadSha256: 'a'.repeat(64),
    });
    const options = { parameters, correlationId: parameters.causationId, authorityId: 'test-authority',
      acceptanceReceipt: { test: true }, persistence, env: { EXECUTOR_TENANT_ID: binding.tenantId } };
    return { persistence, execute, options };
  };
  test('claims before invoking and persists non-submitting result', async () => {
    const { persistence, execute, options } = setup();
    const result = await executePersistedFnbR1(options, execute);
    expect(persistence.claim.mock.invocationCallOrder[0]).toBeLessThan(execute.mock.invocationCallOrder[0]);
    expect(persistence.finish).toHaveBeenCalledWith(binding.tenantId, options.correlationId, 'COMPLETED',
      { result, approvalAcceptanceReceipt: options.acceptanceReceipt });
  });
  test.each(['tenant', 'storage', 'duplicate'])('does not dispatch after %s rejection', async failure => {
    const { persistence, execute, options } = setup();
    if (failure === 'tenant') options.env.EXECUTOR_TENANT_ID = '11111111-1111-4111-8111-111111111111';
    if (failure === 'storage') persistence.assertReady.mockRejectedValue(new Error('unavailable'));
    if (failure === 'duplicate') persistence.claim.mockResolvedValue(false);
    await expect(executePersistedFnbR1(options, execute)).rejects.toThrow();
    expect(execute).not.toHaveBeenCalled();
    expect(persistence.finish).not.toHaveBeenCalled();
  });
  test('interrupted dispatch records UNKNOWN without retry', async () => {
    const { persistence, execute, options } = setup();
    execute.mockRejectedValue(new Error('upstream secret must not escape'));
    await expect(executePersistedFnbR1(options, execute)).rejects.toThrow('R1 execution interrupted');
    expect(persistence.finish).toHaveBeenCalledWith(binding.tenantId, options.correlationId, 'UNKNOWN',
      { errorCode: 'R1_EXECUTION_INTERRUPTED', retryAllowed: false });
    expect(execute).toHaveBeenCalledTimes(1);
  });
  test('unknown bank result stays UNKNOWN in storage', async () => {
    const { persistence, execute, options } = setup();
    execute.mockResolvedValue({ executionStatus: 'UNKNOWN' });
    await executePersistedFnbR1(options, execute);
    expect(persistence.finish.mock.calls[0][2]).toBe('UNKNOWN');
  });
});

describe('protected binding preparation from reviewed records', () => {
  const specification = {
    runbookId: FNB_R1_EFT_RUNBOOK_ID,
    payment: { amount: '1.00', currency: 'ZAR', sourceAccountName: 'THORIUM QA', sourceAccountSuffix: '9385',
      beneficiaryName: 'BW Maiden', beneficiaryAccountSuffix: '6273' },
    environment: { selected: 'QA', financialEffect: 'REAL_MONEY', selectedSourceAccountEnvironmentVariable: 'FNB_QA_ACCOUNT_ID' },
    submissionContract: { executionDate: '2026-09-14', initiatingPartyBIC: 'FIRNZAJJ', creditorBranchId: '250655' },
  };
  const record = { target: { accountNumber: binding.beneficiaryAccount, accountHolder: 'BW Maiden', currency: 'ZAR' } };
  test('materializes supplied routing and validates through the actual dispatcher', () => {
    const serialized = prepareFnbR1BindingFromSpec(specification, record, '11119385', binding.validUntil, now);
    const prepared = prepareFnbR1Parameters({ environment: 'QA', reference: parameters.reference,
      idempotencyId: parameters.idempotencyId, causationId: parameters.causationId, execute: false }, serialized, now);
    const payload = JSON.parse(prepareFnbR1Eft(prepared, serialized, now).body);
    expect(payload.groupHeader.initiatingPartyBIC).toBe('FIRNZAJJ');
    expect(payload.paymentInformation[0].requestedExecutionDate).toBe('2026-09-14');
    expect(payload.paymentInformation[0].debtorAccount.accountNumber).toBe('11119385');
    expect(payload.paymentInformation[0].creditTransferTransactionInformation[0].creditorAgent.branchId).toBe('250655');
  });
  test.each([undefined, '', '11111111'])('rejects missing or mismatched source account: %s', account => {
    expect(() => prepareFnbR1BindingFromSpec(specification, record, account, binding.validUntil, now)).toThrow();
  });
  test('rejects an expired binding and a different beneficiary identity', () => {
    expect(() => prepareFnbR1BindingFromSpec(specification, record, '11119385', now.toISOString(), now)).toThrow('expired');
    expect(() => prepareFnbR1BindingFromSpec(specification, { target: { ...record.target, accountHolder: 'OTHER' } },
      '11119385', binding.validUntil, now)).toThrow();
  });
});

test('deployment wires selected QA credentials without a LIVE credential fallback', () => {
  const deployment = parseAllDocuments(readFileSync(path.resolve(__dirname, '../../../deploy/k8s/mcp-runbook-executor/deployment.yaml'), 'utf8'))
    .map(document => document.toJSON())
    .find(document => document?.kind === 'Deployment');
  const container = deployment.spec.template.spec.containers.find((item: { name: string }) => item.name === 'mcp-runbook-executor');
  const environment = new Map(container.env.map((entry: { name: string }) => [entry.name, entry]));
  expect(environment.get('FNB_R1_BINDING_PATH')).toMatchObject({ value: '/mnt/fnb-r1/binding.json' });
  for (const [name, key] of [['FNB_QA_CLIENT_ID', 'client-id'], ['FNB_QA_CLIENT_SECRET', 'client-secret'], ['FNB_QA_ACCOUNT_ID', 'account-id']]) {
    expect(environment.get(name)).toEqual({ name, valueFrom: { secretKeyRef: { name: 'runbook-executor-fnb-r1-qa', key } } });
  }
  expect(environment.has('FNB_R1_CLIENT_ID')).toBe(false);
  expect(environment.has('FNB_R1_CLIENT_SECRET')).toBe(false);
  const provider = parse(readFileSync(path.resolve(__dirname, '../../../deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml'), 'utf8'));
  expect(provider.spec.parameters.useVMManagedIdentity).toBe('false');
  expect(provider.spec.secretObjects[0]).toEqual({ secretName: 'runbook-executor-fnb-r1-qa', type: 'Opaque', data: [
    { objectName: 'fnb-qa-client-id', key: 'client-id' }, { objectName: 'fnb-qa-client-secret', key: 'client-secret' },
    { objectName: 'fnb-qa-account-id', key: 'account-id' },
  ] });
  expect(deployment.spec.template.spec.volumes).toContainEqual({ name: 'fnb-r1-qa-credentials', csi: {
    driver: 'secrets-store.csi.k8s.io', readOnly: true, volumeAttributes: { secretProviderClass: provider.metadata.name },
  } });
  expect(container.volumeMounts).toContainEqual({ name: 'fnb-r1-binding', mountPath: '/mnt/fnb-r1', readOnly: true });
  expect(deployment.spec.template.spec.volumes).toContainEqual({ name: 'fnb-r1-binding', secret: {
    secretName: 'runbook-executor-fnb-r1', defaultMode: 288, items: [{ key: 'binding.json', path: 'binding.json' }],
  } });
});

test.each([false, true])('prepares exact approval parameters without leaking routing, execute=%s', execute => {
  const prepared = prepareFnbR1Parameters({
    environment: 'QA', reference: parameters.reference, idempotencyId: parameters.idempotencyId,
    causationId: parameters.causationId, execute,
  }, bindingJson, now);
  expect(prepared).toEqual({ ...parameters, execute });
  const serialized = JSON.stringify(prepared);
  expect(serialized).not.toContain(binding.beneficiaryAccount);
  expect(serialized).not.toContain(binding.sourceName);
  expect(prepared).not.toHaveProperty('sourceAccount');
  expect(prepared).not.toHaveProperty('approvalEnvelope');
});

test('preparation rejects a mismatched environment using the same runtime validator', () => {
  expect(() => prepareFnbR1Parameters({
    environment: 'LIVE', reference: parameters.reference, idempotencyId: parameters.idempotencyId,
    causationId: parameters.causationId, execute: true,
  }, bindingJson, now)).toThrow('environments differ');
});

test('builds one exact deterministic R1 instruction without generated payment identifiers', () => {
  const first = prepareFnbR1Eft(parameters, bindingJson, now);
  expect(first).toEqual(prepareFnbR1Eft(parameters, bindingJson, now));
  expect(first.paymentBacking).toEqual(binding.paymentBacking);
  const payload = JSON.parse(first.body);
  expect(payload.groupHeader.totalControlSum).toBe(1);
  expect(payload.paymentInformation).toHaveLength(1);
  expect(payload.paymentInformation[0].creditTransferTransactionInformation).toHaveLength(1);
  expect(payload.paymentInformation[0].creditTransferTransactionInformation[0]).toMatchObject({
    endToEndId: parameters.reference, amount: { value: 1, currency: 'ZAR' },
    creditorAccount: { accountNumber: binding.beneficiaryAccount },
  });
});

test.each([{ amount: '10000000.00' }, { amount: 1 }, { currency: 'USD' },
  { environment: 'LIVE' }, { bindingSha256: '0'.repeat(64) }, { beneficiaryAccount: 'override' },
  { creationDateTime: '2026-09-13T10:00:00Z' }])('rejects request drift %j', change => {
  expect(() => prepareFnbR1Eft({ ...parameters, ...change }, bindingJson, now)).toThrow();
});

test.each([{ executionDate: '2026-02-30' }, { beneficiaryAccount: '33333333' },
  { validUntil: '2026-09-13T11:00:00Z' }, { creditorBranchId: '' },
  { sourceAccount: binding.beneficiaryAccount }])('rejects invalid binding %j', change => {
  const altered = JSON.stringify({ ...binding, ...change });
  expect(() => prepareFnbR1Eft({ ...parameters, bindingSha256: createHash('sha256').update(altered).digest('hex') }, altered, now)).toThrow();
});

test('accepts the R1 binding without escrow or insurance backing references', () => {
  const { paymentBacking, ...withoutBacking } = binding;
  const serialized = JSON.stringify(withoutBacking);
  expect(prepareFnbR1Eft({ ...parameters, bindingSha256: createHash('sha256').update(serialized).digest('hex') }, serialized, now).paymentBacking)
    .toBeUndefined();
});

test.each([
  { ...binding.paymentBacking, escrowVaultId: '' },
  { ...binding.paymentBacking, insuranceVaultId: binding.paymentBacking.escrowVaultId },
  { ...binding.paymentBacking, currency: 'USD' },
  { ...binding.paymentBacking, tenantId: '11111111-1111-4111-8111-111111111111' },
])('rejects inconsistent optional payment backing references when supplied', paymentBacking => {
  const altered = JSON.stringify({ ...binding, paymentBacking });
  expect(() => prepareFnbR1Eft({ ...parameters, bindingSha256: createHash('sha256').update(altered).digest('hex') }, altered, now)).toThrow();
});

describe('runtime submission with isolated credentials and storage', () => {
  let directory: string;
  let env: NodeJS.ProcessEnv;
  let persistence: jest.Mocked<Pick<ExecutorPersistence, 'claimOperation' | 'putArtifact'>>;
  beforeEach(async () => {
    directory = await mkdtemp(path.join(tmpdir(), 'fnb-r1-test-'));
    await writeFile(path.join(directory, 'binding.json'), bindingJson);
    env = { FNB_R1_BINDING_PATH: path.join(directory, 'binding.json'),
      FNB_R1_ALLOW_SEND: 'true', FNB_QA_CLIENT_ID: 'test-only', FNB_QA_CLIENT_SECRET: 'test-only' };
    const references = new Set<string>();
    const identifiers = new Set<string>();
    persistence = {
      claimOperation: jest.fn(async input => {
        if (references.has(input.reference) || identifiers.has(input.idempotencyId)) return false;
        references.add(input.reference);
        identifiers.add(input.idempotencyId);
        return true;
      }),
      putArtifact: jest.fn<ReturnType<ExecutorPersistence['putArtifact']>, Parameters<ExecutorPersistence['putArtifact']>>(async () => 'a'.repeat(64)),
    };
  });
  afterEach(async () => { await rm(directory, { recursive: true, force: true }); });
  const tokenResponse = () => new Response(JSON.stringify({ access_token: 'test-only-token' }), { status: 200 });

  test.each(['QA', 'LIVE'])('%s submission needs no owner ID, separate bank confirmation or backing references', async environment => {
    const { paymentBacking, complianceEvidenceSha256, sourceAuthorityEvidenceSha256,
      beneficiaryEvidenceSha256, executionDateEvidenceSha256, ...withoutBacking } = binding;
    const serialized = JSON.stringify({ ...withoutBacking, environment });
    await writeFile(path.join(directory, 'binding.json'), serialized);
    const request = jest.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(new Response('{}'));
    const result = await executeFnbR1Eft({
      parameters: { ...parameters, environment, execute: true, bindingSha256: createHash('sha256').update(serialized).digest('hex') },
      correlationId: parameters.causationId, now, request, persistence,
      env: { ...env, FNB_R1_CLIENT_ID: 'test-only', FNB_R1_CLIENT_SECRET: 'test-only' },
    });
    expect(result).toMatchObject({ submissionAttempted: true, executionStatus: 'UNKNOWN', beneficiaryCreditConfirmed: false });
    expect(persistence.claimOperation).toHaveBeenCalledTimes(1);
    expect(persistence.putArtifact).toHaveBeenCalledTimes(1);
    expect(persistence.putArtifact.mock.calls[0][2]).toMatch(/\.response\.json$/);
    expect(request.mock.calls[1][0]).toContain('/paymentExecution/initiate/v1');
  });

  test('binding without separate bank confirmation still requires explicit send enablement', async () => {
    const { paymentBacking, complianceEvidenceSha256, sourceAuthorityEvidenceSha256,
      beneficiaryEvidenceSha256, executionDateEvidenceSha256, ...minimalBinding } = binding;
    const serialized = JSON.stringify(minimalBinding);
    await writeFile(path.join(directory, 'binding.json'), serialized);
    const request = jest.fn();
    await expect(executeFnbR1Eft({
      parameters: { ...parameters, execute: true, bindingSha256: createHash('sha256').update(serialized).digest('hex') },
      correlationId: parameters.causationId, now, request, persistence,
      env: { ...env, FNB_R1_ALLOW_SEND: 'false' },
    })).rejects.toThrow('disabled');
    expect(request).not.toHaveBeenCalled();
  });

  test('defaults to no network activity and no submission claims', async () => {
    const request = jest.fn();
    expect(await executeFnbR1Eft({ parameters, correlationId: parameters.causationId, env, now, request })).toMatchObject({
      executionStatus: 'VALIDATED_NOT_SUBMITTED', submissionAttempted: false,
    });
    expect(request).not.toHaveBeenCalled();
    expect(await readdir(directory)).toEqual(['binding.json']);
  });

  test('disabled send cannot call OAuth or bank', async () => {
    const request = jest.fn();
    await expect(executeFnbR1Eft({ parameters: { ...parameters, execute: true }, correlationId: parameters.causationId,
      env: { ...env, FNB_R1_ALLOW_SEND: 'false' }, now, request })).rejects.toThrow('disabled');
    expect(request).not.toHaveBeenCalled();
  });

  test.each([200, 400, 503])('persists HTTP %i as unverified, without claiming credit, and blocks repeat submission', async status => {
    const request = jest.fn().mockResolvedValueOnce(tokenResponse())
      .mockResolvedValueOnce(new Response('{"bank":"test-response"}', { status }))
      .mockResolvedValueOnce(tokenResponse());
    const options = { parameters: { ...parameters, execute: true }, correlationId: parameters.causationId, env, now, request, persistence };
    expect(await executeFnbR1Eft(options)).toMatchObject({ status: 'FAILED', executionStatus: 'UNKNOWN',
      submissionAttempted: true, beneficiaryCreditConfirmed: false, upstreamStatus: status });
    await expect(executeFnbR1Eft(options)).rejects.toThrow();
    expect(request.mock.calls.filter(([url]) => String(url).includes('/initiate/'))).toHaveLength(1);
    expect(persistence.putArtifact.mock.calls.filter(([, , name]) => name.endsWith('.response.json'))).toHaveLength(1);
    const backing = persistence.putArtifact.mock.calls.find(([, , name]) => name === 'payment-backing.references.json');
    expect(JSON.parse(backing![3].toString())).toMatchObject({ ...binding.paymentBacking, backingVerified: false });
  });

  test('timeout remains UNKNOWN, retained claim blocks a second send', async () => {
    const request = jest.fn().mockResolvedValueOnce(tokenResponse()).mockRejectedValueOnce(new Error('test timeout'))
      .mockResolvedValueOnce(tokenResponse());
    const options = { parameters: { ...parameters, execute: true }, correlationId: parameters.causationId, env, now, request, persistence };
    expect(await executeFnbR1Eft(options))
      .toMatchObject({ status: 'FAILED', executionStatus: 'UNKNOWN', submissionAttempted: true, movementExecuted: null });
    await expect(executeFnbR1Eft(options)).rejects.toThrow();
    expect(request.mock.calls.filter(([url]) => String(url).includes('/initiate/'))).toHaveLength(1);
  });

  test('same idempotency ID with a changed reference cannot submit again', async () => {
    const request = jest.fn().mockResolvedValueOnce(tokenResponse())
      .mockResolvedValueOnce(new Response('{}')).mockResolvedValueOnce(tokenResponse());
    const options = { parameters: { ...parameters, execute: true }, correlationId: parameters.causationId, env, now, request, persistence };
    await executeFnbR1Eft(options);
    await expect(executeFnbR1Eft({ ...options, parameters: { ...options.parameters, reference: 'TEST-R1-002' } })).rejects.toThrow();
    expect(request.mock.calls.filter(([url]) => String(url).includes('/initiate/'))).toHaveLength(1);
  });

  test('database claim failure prevents bank submission', async () => {
    persistence.claimOperation.mockRejectedValueOnce(new Error('database unavailable'));
    const request = jest.fn().mockResolvedValueOnce(tokenResponse());
    await expect(executeFnbR1Eft({ parameters: { ...parameters, execute: true }, correlationId: parameters.causationId,
      env, now, request, persistence })).rejects.toThrow('unavailable');
    expect(request.mock.calls.filter(([url]) => String(url).includes('/initiate/'))).toHaveLength(0);
  });
  test('backing reference persistence failure prevents bank submission', async () => {
    persistence.putArtifact.mockRejectedValueOnce(new Error('database unavailable'));
    const request = jest.fn().mockResolvedValueOnce(tokenResponse());
    await expect(executeFnbR1Eft({ parameters: { ...parameters, execute: true }, correlationId: parameters.causationId,
      env, now, request, persistence })).rejects.toThrow('unavailable');
    expect(persistence.claimOperation).not.toHaveBeenCalled();
    expect(request.mock.calls.filter(([url]) => String(url).includes('/initiate/'))).toHaveLength(0);
  });

  test('LIVE dry run needs a matching binding but makes no bank call', async () => {
    const liveBinding = JSON.stringify({ ...binding, environment: 'LIVE' });
    await writeFile(path.join(directory, 'binding.json'), liveBinding);
    const live = { ...parameters, environment: 'LIVE', bindingSha256: createHash('sha256').update(liveBinding).digest('hex') };
    const request = jest.fn();
    expect(await executeFnbR1Eft({ parameters: live, correlationId: parameters.causationId, env, now, request }))
      .toMatchObject({ environment: 'LIVE', executionStatus: 'VALIDATED_NOT_SUBMITTED', submissionAttempted: false });
    expect(request).not.toHaveBeenCalled();
    await expect(executeFnbR1Eft({ parameters: { ...live, execute: true }, correlationId: parameters.causationId, env, now, request, persistence }))
      .rejects.toThrow('FNB_R1_CLIENT_ID');
    expect(request).not.toHaveBeenCalled();
  });

  test('LIVE uses the same endpoint with explicitly bound credentials and reports unknown movement', async () => {
    const liveBinding = JSON.stringify({ ...binding, environment: 'LIVE' });
    await writeFile(path.join(directory, 'binding.json'), liveBinding);
    const live = { ...parameters, environment: 'LIVE', execute: true, bindingSha256: createHash('sha256').update(liveBinding).digest('hex') };
    const request = jest.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(new Response('{}'));
    const result = await executeFnbR1Eft({ parameters: live, correlationId: parameters.causationId,
      env: { ...env, FNB_R1_CLIENT_ID: 'explicit-test-id', FNB_R1_CLIENT_SECRET: 'explicit-test-secret' }, now, request, persistence });
    expect(result).toMatchObject({ environment: 'LIVE', executionStatus: 'UNKNOWN', movementExecuted: null, beneficiaryCreditConfirmed: false });
    expect(request.mock.calls[1][0]).toBe('https://api.p.fnb.co.za/apigateway/paymentExecution/initiate/v1');
    expect(request.mock.calls[0][1].body).toContain('client_id=explicit-test-id');
  });
});