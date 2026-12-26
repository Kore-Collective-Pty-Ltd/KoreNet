import { handleR1RailTest, R1RailTestDependencies, R1BankAcknowledgement } from './r1RailTestHandler';

const request = {
  testId: 'R1-FNB-RTGS', amount: '1.00', currency: 'ZAR', environment: 'QA',
  reference: 'R1-TEST-001', correlationId: 'b73723e1-5ca3-438a-ac1b-ab8d3584ad3a',
  causationId: 'b73723e1-5ca3-438a-ac1b-ab8d3584ad3a',
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', evidenceReference: 'test-evidence',
};

function fixture() {
  const dependencies: jest.Mocked<R1RailTestDependencies> = {
    resolveAccount: jest.fn<ReturnType<R1RailTestDependencies['resolveAccount']>, Parameters<R1RailTestDependencies['resolveAccount']>>(async alias => ({
      alias, accountId: `test-${alias}`, bank: alias === 'BWM-STD-SIGNATURE' ? 'STANDARD_BANK' : 'FNB',
      currency: 'ZAR', active: true,
    })),
    verifyEvidence: jest.fn<ReturnType<R1RailTestDependencies['verifyEvidence']>, Parameters<R1RailTestDependencies['verifyEvidence']>>(async () => undefined),
    authorizeExecution: jest.fn<ReturnType<R1RailTestDependencies['authorizeExecution']>, Parameters<R1RailTestDependencies['authorizeExecution']>>(async () => undefined),
    claimSubmission: jest.fn<ReturnType<R1RailTestDependencies['claimSubmission']>, Parameters<R1RailTestDependencies['claimSubmission']>>(async () => true),
    submit: jest.fn<ReturnType<R1RailTestDependencies['submit']>, Parameters<R1RailTestDependencies['submit']>>(async instruction => ({
      disposition: 'ACCEPTED', rail: instruction.rail, environment: instruction.request.environment,
      reference: instruction.request.reference, bankReference: 'test-bank-ack',
      bankEvidenceReference: 'test-bank-evidence', amount: '1.00', currency: 'ZAR',
    })),
    recordResult: jest.fn<ReturnType<R1RailTestDependencies['recordResult']>, Parameters<R1RailTestDependencies['recordResult']>>(async () => undefined),
    publishAudit: jest.fn<ReturnType<R1RailTestDependencies['publishAudit']>, Parameters<R1RailTestDependencies['publishAudit']>>(async () => undefined),
    alertOps: jest.fn<ReturnType<R1RailTestDependencies['alertOps']>, Parameters<R1RailTestDependencies['alertOps']>>(async () => undefined),
  };
  return dependencies;
}

test('defaults to validation without authorization, claims or submission', async () => {
  const dependencies = fixture();
  expect(await handleR1RailTest(request, dependencies)).toMatchObject({
    status: 'VALIDATED_NOT_SUBMITTED', submissionAttempted: false,
  });
  expect(dependencies.authorizeExecution).not.toHaveBeenCalled();
  expect(dependencies.claimSubmission).not.toHaveBeenCalled();
  expect(dependencies.submit).not.toHaveBeenCalled();
});

test.each(['RTGS', 'PASA', 'PAYSHAP'])('binds both routes for %s', async rail => {
  for (const route of ['FNB', 'INTERBANK']) {
    const dependencies = fixture();
    const result = await handleR1RailTest({ ...request, testId: `R1-${route}-${rail}`, execute: true }, dependencies);
    expect(result.status).toBe('SUBMITTED_AWAITING_CREDIT');
    expect(result.certificationStatus).toBe('NOT_ESTABLISHED');
    expect(dependencies.submit).toHaveBeenCalledTimes(1);
    expect(dependencies.submit.mock.calls[0][0]).toMatchObject({
      rail, source: { alias: route === 'FNB' ? 'KC-FNB' : 'BWM-STD-SIGNATURE' },
      destination: { alias: route === 'FNB' ? 'BWM-FNB' : 'KC-FNB' },
    });
    expect(dependencies.authorizeExecution.mock.invocationCallOrder[0])
      .toBeLessThan(dependencies.claimSubmission.mock.invocationCallOrder[0]);
    expect(dependencies.claimSubmission.mock.invocationCallOrder[0])
      .toBeLessThan(dependencies.submit.mock.invocationCallOrder[0]);
  }
});

test.each([{ amount: '1.01' }, { amount: 1 }, { testId: 'R1-CAPITEC-RTGS' },
  { currency: 'USD' }, { execute: 'true' }, { destinationAccount: 'override' }])(
  'rejects invalid or extra parameters %j', async change => {
    const dependencies = fixture();
    await expect(handleR1RailTest({ ...request, ...change }, dependencies)).rejects.toThrow();
    expect(dependencies.submit).not.toHaveBeenCalled();
  },
);

test.each(['verifyEvidence', 'authorizeExecution', 'claimSubmission'] as const)(
  'fails closed when %s fails', async method => {
    const dependencies = fixture();
    dependencies[method].mockRejectedValueOnce(new Error('private provider details'));
    await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow('blocked before submission');
    expect(dependencies.submit).not.toHaveBeenCalled();
    expect(dependencies.alertOps).toHaveBeenCalled();
    expect(JSON.stringify(dependencies.publishAudit.mock.calls)).not.toContain('private provider');
  },
);

test('duplicate claim never submits', async () => {
  const dependencies = fixture();
  dependencies.claimSubmission.mockResolvedValue(false);
  await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow();
  expect(dependencies.submit).not.toHaveBeenCalled();
});

test('wrong resolved account never submits', async () => {
  const dependencies = fixture();
  dependencies.resolveAccount.mockResolvedValueOnce({ alias: 'BWM-FNB', accountId: 'wrong', bank: 'FNB', currency: 'ZAR', active: true });
  await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow();
  expect(dependencies.submit).not.toHaveBeenCalled();
});

test('timeout is persisted as UNKNOWN and never retried', async () => {
  const dependencies = fixture();
  dependencies.submit.mockRejectedValue(new Error('timeout'));
  expect(await handleR1RailTest({ ...request, execute: true }, dependencies)).toMatchObject({ status: 'UNKNOWN' });
  expect(dependencies.submit).toHaveBeenCalledTimes(1);
  expect(dependencies.recordResult).toHaveBeenCalled();
  expect(dependencies.alertOps).toHaveBeenCalled();
});

test.each([{ rail: 'PAYSHAP' }, { environment: 'LIVE' }, { reference: 'OTHER' },
  { bankReference: '' }, { bankEvidenceReference: '' }, { amount: '2.00' }])(
  'mismatched acknowledgement remains UNKNOWN %j', async change => {
    const dependencies = fixture();
    dependencies.submit.mockResolvedValue({
      disposition: 'ACCEPTED', rail: 'RTGS', environment: 'QA', reference: request.reference,
      bankReference: 'test-bank', bankEvidenceReference: 'test-evidence', amount: '1.00', currency: 'ZAR',
      ...change,
    } as R1BankAcknowledgement);
    expect((await handleR1RailTest({ ...request, execute: true }, dependencies)).status).toBe('UNKNOWN');
  },
);

test('persistence failure after submission alerts and never retries', async () => {
  const dependencies = fixture();
  dependencies.recordResult.mockRejectedValue(new Error('storage unavailable'));
  await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow('do not retry');
  expect(dependencies.submit).toHaveBeenCalledTimes(1);
  expect(dependencies.alertOps).toHaveBeenCalled();
});

test('inactive account is rejected before submission', async () => {
  const dependencies = fixture();
  dependencies.resolveAccount.mockResolvedValueOnce({
    alias: 'KC-FNB', accountId: 'test-source', bank: 'FNB', currency: 'ZAR', active: false,
  });
  await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow();
  expect(dependencies.submit).not.toHaveBeenCalled();
});

test('rejection is recorded and alerted without implying certification', async () => {
  const dependencies = fixture();
  dependencies.submit.mockResolvedValue({
    disposition: 'REJECTED', rail: 'RTGS', environment: 'QA', reference: request.reference,
    bankReference: 'test-rejection', bankEvidenceReference: 'test-evidence', amount: '1.00', currency: 'ZAR',
  });
  expect(await handleR1RailTest({ ...request, execute: true }, dependencies)).toMatchObject({
    status: 'REJECTED', certificationStatus: 'NOT_ESTABLISHED', submissionAttempted: true,
  });
  expect(dependencies.alertOps).toHaveBeenCalled();
});

test('audit failure before dispatch retains the claim and never submits', async () => {
  const dependencies = fixture();
  dependencies.publishAudit.mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('bus unavailable'));
  await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow('blocked before submission');
  expect(dependencies.claimSubmission).toHaveBeenCalledTimes(1);
  expect(dependencies.submit).not.toHaveBeenCalled();
});

test('audit failure after submission alerts without retrying', async () => {
  const dependencies = fixture();
  dependencies.publishAudit.mockResolvedValueOnce(undefined).mockResolvedValueOnce(undefined)
    .mockRejectedValueOnce(new Error('bus unavailable'));
  await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow('do not retry');
  expect(dependencies.recordResult).toHaveBeenCalledTimes(1);
  expect(dependencies.submit).toHaveBeenCalledTimes(1);
  expect(dependencies.alertOps).toHaveBeenCalled();
});

test('notification failure remains visible and both notification paths are attempted', async () => {
  const dependencies = fixture();
  dependencies.verifyEvidence.mockRejectedValue(new Error('evidence unavailable'));
  dependencies.publishAudit.mockRejectedValue(new Error('bus unavailable'));
  await expect(handleR1RailTest({ ...request, execute: true }, dependencies)).rejects.toThrow('notification incomplete');
  expect(dependencies.alertOps).toHaveBeenCalledTimes(1);
  expect(dependencies.submit).not.toHaveBeenCalled();
});
