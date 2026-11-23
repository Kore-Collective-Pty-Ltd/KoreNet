import type { PoolClient } from './sqlFacade';
import { fingerprintLedgerFreezeSchema, ledgerFreezeCatalogSql, LEDGER_FREEZE_CATALOG_VERSION } from './ledgerFreezeSchemaFingerprint';
import { hashApprovalParameters } from './approvalEnvelope';

const baseline = () => [
  { kind: 'relation', identity: 'dbo.ShadowLedgerEntries', definition: '{"type":"U"}' },
  { kind: 'relation', identity: 'dbo.LedgerFrozenKoreIds', definition: '{"type":"U"}' },
  { kind: 'trigger', identity: 'dbo.ledger_entry_freeze_guard', definition: '{"type":"TR"}' },
];
const client = (rows: unknown) => ({ query: jest.fn().mockResolvedValue({ rows }) });
describe('read-only catalog fingerprint', () => {
  test('stable across row ordering and uses one bounded parameterized SELECT', async () => {
    const first = client(baseline()); const second = client(baseline().reverse());
    expect(await fingerprintLedgerFreezeSchema(first as unknown as PoolClient))
      .toBe(await fingerprintLedgerFreezeSchema(second as unknown as PoolClient));
    expect(first.query).toHaveBeenCalledTimes(1);
    expect(first.query).toHaveBeenCalledWith(ledgerFreezeCatalogSql,
      ['ledger_freeze', 'dbo', 'ShadowLedgerEntries', 'LedgerFrozenKoreIds', 2049]);
    expect(ledgerFreezeCatalogSql).not.toContain('last_value');
  });
  test('includes table permissions and versions the changed fingerprint scope', async () => {
    expect(ledgerFreezeCatalogSql).toContain('sys.database_permissions');
    expect(ledgerFreezeCatalogSql).toContain('sys.sequences');
    expect(LEDGER_FREEZE_CATALOG_VERSION).toBe(3);
    const rows = baseline().sort((left, right) => {
      const leftKey = `${left.kind}:${left.identity}`;
      const rightKey = `${right.kind}:${right.identity}`;
      return leftKey < rightKey ? -1 : leftKey > rightKey ? 1 : 0;
    });
    expect(await fingerprintLedgerFreezeSchema(client(rows) as unknown as PoolClient))
      .not.toBe(hashApprovalParameters({ version: 1, scope: 'ledger-freeze-catalog', rows }));
  });
  test('detects addition and removal of a table permission', async () => {
    const original = await fingerprintLedgerFreezeSchema(client(baseline()) as unknown as PoolClient);
    const rows = [...baseline(), { kind: 'permission', identity: 'dbo.ShadowLedgerEntries:writer:SELECT', definition: '{"permission":"SELECT","state":"GRANT","grantee":"writer"}' }];
    expect(await fingerprintLedgerFreezeSchema(client(rows) as unknown as PoolClient)).not.toBe(original);
    expect(await fingerprintLedgerFreezeSchema(client(baseline()) as unknown as PoolClient)).toBe(original);
  });
  test.each(['trigger', 'module', 'permission', 'constraint', 'index', 'sequence', 'column', 'relation', 'schema'])(
    'changes when %s metadata changes', async kind => {
      const first = client([...baseline(), { kind, identity: 'test-object', definition: 'before' }]);
      const second = client([...baseline(), { kind, identity: 'test-object', definition: 'after' }]);
      expect(await fingerprintLedgerFreezeSchema(first as unknown as PoolClient))
        .not.toBe(await fingerprintLedgerFreezeSchema(second as unknown as PoolClient));
    });
  test.each([[], baseline().slice(1), [...baseline(), baseline()[0]],
    [{ kind: 'relation', identity: 'bad', definition: null }],
    Array.from({ length: 2049 }, (_, index) => ({ kind: 'relation', identity: String(index), definition: '' })),
  ].map(rows => ({ rows })))('rejects missing, duplicate, invalid or truncated metadata %#', async ({ rows }) => {
    await expect(fingerprintLedgerFreezeSchema(client(rows) as unknown as PoolClient)).rejects.toThrow();
  });
  test('propagates database failures without producing a fingerprint', async () => {
    const database = { query: jest.fn().mockRejectedValue(new Error('test offline')) };
    await expect(fingerprintLedgerFreezeSchema(database as unknown as PoolClient)).rejects.toThrow('test offline');
  });
});
