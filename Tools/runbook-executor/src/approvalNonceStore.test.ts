import type { TableClient } from '@azure/data-tables';
import { AzureTableApprovalNonceStore, loadApprovalNonceStoreFromEnv } from './approvalNonceStore';
import { type ApprovalProvenanceClaim, sealApprovalProvenanceClaim } from './approvalProvenance';

const claim: ApprovalProvenanceClaim = {
  schemaVersion: 1,
  eventType: 'RUNBOOK_APPROVAL_ACCEPTED',
  recordedAt: '2026-07-11T10:00:00.000Z',
  nonceSha256: 'a'.repeat(64),
  authorityId: 'koreid:authority:board-001',
  authorityRole: 'sovereign-approver',
  sourceChannel: 'teams-governance',
  runbookId: 'RB-TEST-001',
  correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
  parametersSha256: 'b'.repeat(64),
  algorithm: 'RS256',
  issuedAt: '2026-07-11T09:59:00.000Z',
  expiresAt: '2026-07-11T10:04:00.000Z',
  envelopeSha256: 'c'.repeat(64),
  signature: 'signed-envelope',
  acceptanceReceiptJson: JSON.stringify({
    schemaVersion: 1,
    eventType: 'APPROVAL_ACCEPTANCE_RECEIPT',
    acceptedAt: '2026-07-11T10:00:00.000Z',
    correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
    runbookId: 'RB-TEST-001',
    authorityId: 'koreid:authority:board-001',
    nonceSha256: 'a'.repeat(64),
    envelopeSha256: 'c'.repeat(64),
    signerKeyId: 'https://test.vault.azure.net/keys/approval-receipt/version1',
    algorithm: 'RS256',
    signature: 'signed-receipt',
  }),
};

describe('AzureTableApprovalNonceStore', () => {
  it('claims a nonce using an irreversible hash instead of storing the raw nonce', async () => {
    const createEntity = jest.fn().mockResolvedValue(undefined);
    const store = new AzureTableApprovalNonceStore({ createEntity } as unknown as TableClient);
    await expect(store.consume(claim)).resolves.toBe(true);
    expect(createEntity).toHaveBeenCalledWith(expect.objectContaining({
      partitionKey: 'approval-envelope-v1',
      rowKey: expect.stringMatching(/^[a-f0-9]{64}$/),
      eventType: 'RUNBOOK_APPROVAL_ACCEPTED',
      authorityId: 'koreid:authority:board-001',
      recordSha256: expect.stringMatching(/^[a-f0-9]{64}$/),
    }));
    expect(JSON.stringify(createEntity.mock.calls[0][0])).not.toContain('nonce-000000000001');
  });

  it('treats an atomic create conflict as a replay', async () => {
    const createEntity = jest.fn().mockRejectedValue({ statusCode: 409, code: 'EntityAlreadyExists' });
    const store = new AzureTableApprovalNonceStore({ createEntity } as unknown as TableClient);
    await expect(store.consume(claim)).resolves.toBe(false);
  });

  it('asks the remote store again from a new instance and honors its conflict response', async () => {
    const createEntity = jest.fn()
      .mockResolvedValueOnce(undefined)
      .mockRejectedValueOnce({ statusCode: 409, code: 'EntityAlreadyExists' });
    const client = { createEntity } as unknown as TableClient;
    await expect(new AzureTableApprovalNonceStore(client).consume(claim)).resolves.toBe(true);
    await expect(new AzureTableApprovalNonceStore(client).consume(claim)).resolves.toBe(false);
    expect(createEntity).toHaveBeenCalledTimes(2);
    expect(createEntity.mock.calls[1][0]).toEqual(createEntity.mock.calls[0][0]);
  });

  it.each([
    { statusCode: 403, code: 'AuthorizationFailure' },
    { statusCode: 503, code: 'ServerBusy' },
    { code: 'ETIMEDOUT' },
  ])('propagates ambiguous or unavailable persistence without retrying: %j', async failure => {
    const createEntity = jest.fn().mockRejectedValue(failure);
    const store = new AzureTableApprovalNonceStore({ createEntity } as unknown as TableClient);
    await expect(store.consume(claim)).rejects.toBe(failure);
    expect(createEntity).toHaveBeenCalledTimes(1);
  });

  it('does not report success after a lost response, then honors a later conflict', async () => {
    const failure = new Error('test-only lost create response');
    const createEntity = jest.fn().mockRejectedValueOnce(failure)
      .mockRejectedValueOnce({ statusCode: 409, code: 'EntityAlreadyExists' });
    const client = { createEntity } as unknown as TableClient;
    await expect(new AzureTableApprovalNonceStore(client).consume(claim)).rejects.toBe(failure);
    expect(createEntity).toHaveBeenCalledTimes(1);
    await expect(new AzureTableApprovalNonceStore(client).consume(claim)).resolves.toBe(false);
    expect(createEntity).toHaveBeenCalledTimes(2);
  });

  it('fails readiness when the remote read fails without attempting a write', async () => {
    const failure = new Error('test-only unavailable table');
    const next = jest.fn().mockRejectedValue(failure);
    const createEntity = jest.fn();
    const listEntities = jest.fn().mockReturnValue({ byPage: () => ({ next }) });
    const store = new AzureTableApprovalNonceStore({ listEntities, createEntity } as unknown as TableClient);
    await expect(store.assertReady()).rejects.toBe(failure);
    expect(next).toHaveBeenCalledTimes(1);
    expect(createEntity).not.toHaveBeenCalled();
  });

  it('returns bounded filtered records with integrity status', async () => {
    const entity = {
      partitionKey: 'approval-envelope-v1',
      rowKey: claim.nonceSha256,
      ...sealApprovalProvenanceClaim(claim),
    };
    const listEntities = jest.fn().mockReturnValue((async function* () { yield entity; })());
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);

    await expect(store.query({ runbookId: 'RB-TEST-001', limit: 10 })).resolves.toEqual({
      records: [expect.objectContaining({ runbookId: 'RB-TEST-001', integrityValid: true })],
      scanned: 1,
      scanComplete: true,
    });
  });

  it('returns the newest records when more match than the limit, regardless of storage order', async () => {
    const at = (day: number): Record<string, unknown> => {
      const recordedAt = `2026-07-${String(day).padStart(2, '0')}T10:00:00.000Z`;
      const sealed = sealApprovalProvenanceClaim({
        ...claim,
        recordedAt,
        nonceSha256: String(day).padStart(64, '0'),
        correlationId: claim.correlationId,
      });
      return { partitionKey: 'approval-envelope-v1', rowKey: sealed.nonceSha256, ...sealed };
    };
    // Storage yields by row-key hash, so the oldest entities can arrive first.
    const entities = [at(1), at(2), at(3), at(25), at(4)];
    const listEntities = jest.fn().mockReturnValue((async function* () { yield* entities; })());
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);

    const result = await store.query({ runbookId: 'RB-TEST-001', limit: 2 });

    expect(result.records.map((record) => record.recordedAt)).toEqual([
      '2026-07-25T10:00:00.000Z',
      '2026-07-04T10:00:00.000Z',
    ]);
    expect(result).toMatchObject({ scanned: 5, scanComplete: true });
  });

  it('filters at the server before scanning so unrelated rows cannot hide an accepted approval', async () => {
    const unrelated = sealApprovalProvenanceClaim({ ...claim, correlationId: 'unrelated' });
    const matching = sealApprovalProvenanceClaim(claim);
    const entities = [...Array.from({ length: 1200 }, () => unrelated), matching];
    const listEntities = jest.fn().mockImplementation((options: { queryOptions: { filter: string } }) => {
      const remoteFiltered = options.queryOptions.filter.includes(`correlationId eq '${claim.correlationId}'`);
      return (async function* () {
        yield* remoteFiltered ? entities.filter(entity => entity.correlationId === claim.correlationId) : entities;
      })();
    });
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);

    const result = await store.query({
      correlationId: claim.correlationId, runbookId: claim.runbookId, authorityId: claim.authorityId, limit: 5,
    });

    expect(listEntities).toHaveBeenCalledWith({ queryOptions: { filter:
      `PartitionKey eq 'approval-envelope-v1' and correlationId eq '${claim.correlationId}'`
      + ` and runbookId eq '${claim.runbookId}' and authorityId eq '${claim.authorityId}'`,
    } });
    expect(result).toMatchObject({ scanned: 1, scanComplete: true });
    expect(result.records).toEqual([expect.objectContaining({ correlationId: claim.correlationId, integrityValid: true })]);
  });

  it('escapes every caller-supplied OData string literal', async () => {
    const listEntities = jest.fn().mockReturnValue((async function* () {})());
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);
    await store.query({
      correlationId: "corr' or true or correlationId eq 'other",
      runbookId: "RB-O'Brien", authorityId: "owner's-authority", limit: 5,
    });
    expect(listEntities).toHaveBeenCalledWith({ queryOptions: { filter:
      "PartitionKey eq 'approval-envelope-v1' and correlationId eq 'corr'' or true or correlationId eq ''other'"
      + " and runbookId eq 'RB-O''Brien' and authorityId eq 'owner''s-authority'",
    } });
  });

  it('reports a complete empty result only after the filtered iterator is exhausted', async () => {
    const listEntities = jest.fn().mockReturnValue((async function* () {})());
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);
    await expect(store.query({ correlationId: claim.correlationId, limit: 5 })).resolves.toEqual({
      records: [], scanned: 0, scanComplete: true,
    });
  });

  it('propagates a read failure after partial results instead of claiming absence', async () => {
    const failure = new Error('test-only interrupted query');
    const listEntities = jest.fn().mockReturnValue((async function* () {
      yield sealApprovalProvenanceClaim(claim);
      throw failure;
    })());
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);
    await expect(store.query({ correlationId: claim.correlationId, limit: 5 })).rejects.toBe(failure);
    expect(listEntities).toHaveBeenCalledTimes(1);
  });

  it('reports an incomplete scan instead of implying the result is exhaustive', async () => {
    const entity = {
      partitionKey: 'approval-envelope-v1',
      rowKey: claim.nonceSha256,
      ...sealApprovalProvenanceClaim(claim),
    };
    const listEntities = jest.fn().mockReturnValue((async function* () {
      for (let index = 0; index < 1200; index++) yield entity;
    })());
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);

    const result = await store.query({ limit: 1 });

    expect(result.scanComplete).toBe(false);
    expect(result.scanned).toBe(1000);
  });

  it('rejects unbounded direct queries', async () => {
    const store = new AzureTableApprovalNonceStore({} as unknown as TableClient);
    await expect(store.query({ limit: 101 })).rejects.toThrow(/1 to 100/);
  });

  it('fails closed when durable-store configuration is missing', () => {
    expect(() => loadApprovalNonceStoreFromEnv(undefined, undefined)).toThrow(/required/);
  });

  it('proves table availability without writing an entity', async () => {
    const next = jest.fn().mockResolvedValue({ done: true });
    const byPage = jest.fn().mockReturnValue({ next });
    const listEntities = jest.fn().mockReturnValue({ byPage });
    const store = new AzureTableApprovalNonceStore({ listEntities } as unknown as TableClient);
    await expect(store.assertReady()).resolves.toBeUndefined();
    expect(listEntities).toHaveBeenCalledWith({
      queryOptions: { filter: "PartitionKey eq 'approval-envelope-v1'" },
    });
  });
});