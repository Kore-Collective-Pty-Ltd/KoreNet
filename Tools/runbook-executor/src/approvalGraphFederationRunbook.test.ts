import fs from 'node:fs';
import path from 'node:path';
import { DefaultAzureCredential } from '@azure/identity';
import { evaluateChangeFreeze } from './changeFreeze';
import {
  APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID as runbookId, approvalGraphFederationTarget as target,
  dispatchApprovalGraphFederationRunbook as dispatch, federationSnapshotHash,
  FederationRecord, createApprovalFederationPort,
} from './approvalGraphFederationRunbook';

const correlation = '07d89486-d6e7-49f9-8900-a566cfcb16bd';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const record = { id: 'created-id', name: target.name, issuer: target.issuer, subject: target.subject, audiences: [...target.audiences] };
const unrelated = { ...record, id: 'existing-id', name: 'other', subject: 'system:serviceaccount:other:service' };
const intent = { runbookId, requestedAction: 'REPAIR_APPROVAL_GRAPH_FEDERATION', sharedServiceAccountReviewed: true,
  reviewReference: 'review/APPROVAL-RESTORE-001', movesMoney: false, deploymentPerformed: false, roleGrantsChanged: false };
const parameters = (execute = false) => ({ execute, observedFederationSha256: federationSnapshotHash([unrelated]), executionIntentObject: { ...intent } });

afterEach(() => jest.restoreAllMocks());

function mockGraph() {
  jest.spyOn(DefaultAzureCredential.prototype, 'getToken').mockResolvedValue({ token: 'synthetic-test-token', expiresOnTimestamp: Date.now() + 60000 });
  return jest.spyOn(globalThis, 'fetch');
}

const endpoint = `https://graph.microsoft.com/v1.0/applications(appId='${target.applicationClientId}')/federatedIdentityCredentials`;

test('Graph port follows only same-resource pagination and sends correlation headers', async () => {
  const request = mockGraph()
    .mockResolvedValueOnce(new Response(JSON.stringify({ value: [unrelated], '@odata.nextLink': `${endpoint}?$skiptoken=next` })))
    .mockResolvedValueOnce(new Response(JSON.stringify({ value: [record] })));
  expect(await createApprovalFederationPort(correlation).list()).toEqual([unrelated, record]);
  expect(request).toHaveBeenCalledTimes(2);
  expect(request.mock.calls[1][0]).toBe(`${endpoint}?$skiptoken=next`);
  expect(request.mock.calls[0][1]).toMatchObject({ method: 'GET', redirect: 'error', headers: { 'client-request-id': correlation } });
});

test.each([
  'https://attacker.example/steal',
  'http://graph.microsoft.com/v1.0/applications',
  'https://graph.microsoft.com/v1.0/users',
  `https://user:password@graph.microsoft.com${new URL(endpoint).pathname}`,
  `${endpoint}#fragment`,
])('untrusted next link is rejected before forwarding credentials: %s', async next => {
  const request = mockGraph().mockResolvedValueOnce(new Response(JSON.stringify({ value: [], '@odata.nextLink': next })));
  await expect(createApprovalFederationPort(correlation).list()).rejects.toThrow('GRAPH_PAGINATION_UNTRUSTED');
  expect(request).toHaveBeenCalledTimes(1);
});

test('repeating pagination and malformed pages fail closed', async () => {
  const request = mockGraph().mockResolvedValueOnce(new Response(JSON.stringify({ value: [], '@odata.nextLink': endpoint })));
  await expect(createApprovalFederationPort(correlation).list()).rejects.toThrow('GRAPH_PAGINATION_LOOP');
  expect(request).toHaveBeenCalledTimes(1);
  request.mockResolvedValueOnce(new Response(JSON.stringify({ unexpected: [] })));
  await expect(createApprovalFederationPort(correlation).list()).rejects.toThrow();
});

test('create sends only the exact fixed federation record and never retries errors', async () => {
  const request = mockGraph().mockResolvedValueOnce(new Response(JSON.stringify(record), { status: 201 }));
  expect(await createApprovalFederationPort(correlation).create()).toEqual(record);
  expect(request.mock.calls[0][0]).toBe(endpoint);
  expect(request.mock.calls[0][1]?.method).toBe('POST');
  expect(JSON.parse(String(request.mock.calls[0][1]?.body))).toEqual({
    name: target.name, issuer: target.issuer, subject: target.subject, audiences: [...target.audiences],
  });
  request.mockResolvedValueOnce(new Response('SECRET_RESPONSE', { status: 403 }));
  await expect(createApprovalFederationPort(correlation).create()).rejects.toThrow('GRAPH_REQUEST_REJECTED');
  expect(request).toHaveBeenCalledTimes(2);
});

test('missing management token cannot call Graph', async () => {
  const request = mockGraph();
  jest.spyOn(DefaultAzureCredential.prototype, 'getToken').mockResolvedValue({ token: '', expiresOnTimestamp: 0 });
  await expect(createApprovalFederationPort(correlation).list()).rejects.toThrow('GRAPH_AUTH_UNAVAILABLE');
  expect(request).not.toHaveBeenCalled();
});

test('executor registers gated dispatch, vault error routing and manifest packaging', () => {
  const root = path.resolve(__dirname, '../../..');
  const read = (file: string) => fs.readFileSync(path.join(root, file), 'utf8');
  const index = read('Tools/runbook-executor/src/index.ts');
  const start = index.indexOf('runbookId: APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID');
  expect(start).toBeGreaterThan(0);
  const registration = index.slice(start, index.indexOf('\n  },', start));
  for (const text of ['eligibleOnlyAfterArming: true', 'executionIntentRequired: true', 'RUNBOOK_DISABLE_APPROVAL_GRAPH_FEDERATION_REPAIR']) {
    expect(registration).toContain(text);
  }
  const dispatchStart = index.indexOf('} else if (runbookId === APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID)');
  const dispatchBlock = index.slice(dispatchStart, index.indexOf('} else if', dispatchStart + 1));
  expect(dispatchBlock).toContain('await dispatchApprovalGraphFederationRunbook(');
  expect(dispatchBlock).toContain('korenet-vault-errors');
  const manifest = `config/runbooks/${runbookId}.yaml`;
  expect(read('Tools/runbook-executor/Dockerfile')).toContain(`COPY ${manifest}`);
  expect(read('Scripts/deploy/stage-runbook-executor-context.ps1')).toContain(`Copy-RepoPath "${manifest}"`);
  for (const text of ['approvalEnvelopeRequired: true', 'pnrPreflightRequired: true', 'sharedServiceAccountReviewRequired: true']) {
    expect(read(manifest)).toContain(text);
  }
  expect(evaluateChangeFreeze(runbookId, 'true').allowed).toBe(false);
});

test('dry run reads metadata and never creates', async () => {
  const port = { list: jest.fn().mockResolvedValue([unrelated]), create: jest.fn() };
  const result = await dispatch(correlation, phrase, runbookId, parameters(), port);
  expect(result.status).toBe('COMPLETED');
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ outcome: 'WOULD_CREATE', mutationAttempted: false, tokenExchangeVerified: false });
  expect(port.create).not.toHaveBeenCalled();
});

test.each([
  { ...parameters(), image: 'other' },
  { ...parameters(), execute: 'true' },
  { execute: true, executionIntentObject: intent },
  { ...parameters(), executionIntentObject: { ...intent, sharedServiceAccountReviewed: false } },
  { ...parameters(), executionIntentObject: { ...intent, movesMoney: true } },
  { ...parameters(), executionIntentObject: { ...intent, roleGrantsChanged: true } },
  { ...parameters(), executionIntentObject: { ...intent, reviewReference: '' } },
  { ...parameters(), executionIntentObject: { ...intent, deploymentPerformed: true } },
])('invalid intent and parameters fail before reads: %j', async input => {
  const port = { list: jest.fn(), create: jest.fn() };
  expect((await dispatch(correlation, phrase, runbookId, input, port)).status).toBe('FAILED');
  expect(port.list).not.toHaveBeenCalled();
  expect(port.create).not.toHaveBeenCalled();
});

test.each(['bad', ''])('invalid confirmation never reads: %s', async confirmation => {
  const port = { list: jest.fn(), create: jest.fn() };
  expect((await dispatch(correlation, confirmation, runbookId, parameters(), port)).status).toBe('FAILED');
  expect(port.list).not.toHaveBeenCalled();
});

test('creation verifies exact trust and preserves existing records', async () => {
  const port = { list: jest.fn().mockResolvedValueOnce([unrelated]).mockResolvedValueOnce([unrelated])
    .mockResolvedValueOnce([unrelated, record]), create: jest.fn().mockResolvedValue(record) };
  const result = await dispatch(correlation, phrase, runbookId, parameters(true), port);
  expect(result.status).toBe('COMPLETED');
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ outcome: 'CREATED_AND_VERIFIED', createdByThisInvocation: true });
  expect(port.create).toHaveBeenCalledTimes(1);
});

test('existing exact trust is idempotent even after a previous request changed the snapshot', async () => {
  const port = { list: jest.fn().mockResolvedValue([unrelated, record]), create: jest.fn() };
  expect(JSON.parse((await dispatch(correlation, phrase, runbookId, parameters(true), port)).stdoutTail).outcome).toBe('ALREADY_PRESENT');
  expect(port.create).not.toHaveBeenCalled();
});

test.each([
  { records: [{ ...record, issuer: 'https://other.example/' }] },
  { records: [record, { ...record, id: 'second-id' }] },
  { records: [unrelated, unrelated] },
  { records: [{ id: 'invalid' }] },
])('conflicting or malformed records block creation: %j', async ({ records }) => {
  const port = { list: jest.fn().mockResolvedValue(records), create: jest.fn() };
  expect((await dispatch(correlation, phrase, runbookId, parameters(true), port)).status).toBe('FAILED');
  expect(port.create).not.toHaveBeenCalled();
});

test('stale snapshot and recheck drift both block mutation', async () => {
  for (const changedAt of [1, 2]) {
    const list = jest.fn();
    if (changedAt === 2) list.mockResolvedValueOnce([unrelated]);
    list.mockResolvedValue([]);
    const port = { list, create: jest.fn() };
    expect((await dispatch(correlation, phrase, runbookId, parameters(true), port)).status).toBe('FAILED');
    expect(port.create).not.toHaveBeenCalled();
  }
});

test('ambiguous create failure is sanitized and requires reconciliation, without retry', async () => {
  const port = { list: jest.fn().mockResolvedValue([unrelated]), create: jest.fn().mockRejectedValue(new Error('SECRET_VALUE')) };
  const result = await dispatch(correlation, phrase, runbookId, parameters(true), port);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail + result.stdoutTail).not.toContain('SECRET_VALUE');
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ mutationAttempted: true, reconciliationRequired: true, automaticRollbackPerformed: false });
  expect(port.create).toHaveBeenCalledTimes(1);
});

test('post-create verification failure never claims completion or deletes a trust', async () => {
  const port = { list: jest.fn().mockResolvedValue([unrelated]), create: jest.fn().mockResolvedValue(record) };
  const result = await dispatch(correlation, phrase, runbookId, parameters(true), port);
  expect(result.status).toBe('FAILED');
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ createdId: record.id, reconciliationRequired: true });
});

test('snapshot hash ignores ordering but detects changed trust', () => {
  expect(federationSnapshotHash([unrelated, record])).toBe(federationSnapshotHash([record, unrelated]));
  expect(federationSnapshotHash([record])).not.toBe(federationSnapshotHash([{ ...record, issuer: 'changed' }]));
});

test('capacity boundary fails before mutation', async () => {
  const records: FederationRecord[] = Array.from({ length: 20 }, (_, index) => ({ ...unrelated, id: `id-${index}`, name: `name-${index}` }));
  const port = { list: jest.fn().mockResolvedValue(records), create: jest.fn() };
  expect((await dispatch(correlation, phrase, runbookId, parameters(), port)).status).toBe('FAILED');
  expect(port.create).not.toHaveBeenCalled();
});