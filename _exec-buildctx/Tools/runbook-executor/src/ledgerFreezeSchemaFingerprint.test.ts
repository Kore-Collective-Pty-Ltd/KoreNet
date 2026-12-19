import type { PoolClient } from 'pg';
import { fingerprintLedgerFreezeSchema, ledgerFreezeCatalogSql, LEDGER_FREEZE_CATALOG_VERSION } from './ledgerFreezeSchemaFingerprint';
import { hashApprovalParameters } from './approvalEnvelope';

const baseline = () => [
  { kind: 'relation', identity: 'public."ShadowLedgerEntries"', definition: '{"kind":"r"}' },
  { kind: 'relation', identity: 'public."LedgerFrozenKoreIds"', definition: '{"kind":"r"}' },
  { kind: 'trigger', identity: 'public."ShadowLedgerEntries".guard', definition: '{"enabled":"O"}' },
];
const client = (rows: unknown) => ({ query: jest.fn().mockResolvedValue({ rows }) });
describe('read-only catalog fingerprint', () => {
  test('stable across row ordering and uses one bounded parameterized SELECT', async () => {
    const first = client(baseline()); const second = client(baseline().reverse());
    expect(await fingerprintLedgerFreezeSchema(first as unknown as PoolClient))
      .toBe(await fingerprintLedgerFreezeSchema(second as unknown as PoolClient));
    expect(first.query).toHaveBeenCalledTimes(1);
    expect(first.query).toHaveBeenCalledWith(ledgerFreezeCatalogSql,
      ['ledger_freeze', 'public', 'ShadowLedgerEntries', 'LedgerFrozenKoreIds', 2049]);
    expect(ledgerFreezeCatalogSql).not.toContain('last_value');
  });
  test('includes global and schema default grants and versions the changed fingerprint scope', async () => {
    expect(ledgerFreezeCatalogSql).toContain('FROM pg_catalog.pg_default_acl');
    expect(ledgerFreezeCatalogSql).toContain('default_acl.defaclnamespace=0 OR namespace.nspname IN ($1,$2)');
    expect(LEDGER_FREEZE_CATALOG_VERSION).toBe(2);
    const rows = baseline().sort((left, right) => {
      const leftKey = `${left.kind}:${left.identity}`;
      const rightKey = `${right.kind}:${right.identity}`;
      return leftKey < rightKey ? -1 : leftKey > rightKey ? 1 : 0;
    });
    expect(await fingerprintLedgerFreezeSchema(client(rows) as unknown as PoolClient))
      .not.toBe(hashApprovalParameters({ version: 1, scope: 'ledger-freeze-catalog', rows }));
  });
  test('detects addition and removal of a default grant', async () => {
    const original = await fingerprintLedgerFreezeSchema(client(baseline()) as unknown as PoolClient);
    const rows = [...baseline(), { kind: 'default_acl', identity: '["owner",null,"r"]', definition: '{"acl":"writer=arwd/owner"}' }];
    expect(await fingerprintLedgerFreezeSchema(client(rows) as unknown as PoolClient)).not.toBe(original);
    expect(await fingerprintLedgerFreezeSchema(client(baseline()) as unknown as PoolClient)).toBe(original);
  });
  test.each(['trigger', 'function', 'policy', 'constraint', 'index', 'sequence', 'column', 'rule', 'default_acl', 'schema'])(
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