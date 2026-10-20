import { buildQuery, validateOptions } from '../export-ledger-graph';

describe('LedgerGraph export query construction', () => {
  test('binds an account filter without interpolating the value', () => {
    const payload = "acct'; DROP TABLE ledger.ledger_entries; --";
    const query = buildQuery('korenet_graph.v_nodes_tx', 'transaction', {
      outDir: 'out',
      account_id: payload,
    });

    expect(query.text).toContain(`JSON_VALUE(props, '$.account_id') = @p1`);
    expect(query.text).not.toContain(payload);
    expect(query.values).toEqual([payload]);
  });

  test('rejects a view outside the fixed LedgerGraph allowlist', () => {
    expect(() =>
      buildQuery('ledger.ledger_entries; DROP SCHEMA ledger CASCADE' as never, 'transaction', {
        outDir: 'out',
      }),
    ).toThrow('Unsupported LedgerGraph view');
  });

  test('applies account and time filters to transaction edges', () => {
    const query = buildQuery('korenet_graph.v_edges_tx_posting', 'edge', {
      outDir: 'out',
      account_id: 'acct-001',
      from_ts: '2026-08-01T00:00:00Z',
      to_ts: '2026-09-01T00:00:00Z',
    });

    expect(query.text).toContain(`JSON_VALUE(props, '$.account_id') = @p1`);
    expect(query.text).toContain('TRY_CONVERT(datetime2, @p2, 127)');
    expect(query.text).toContain('TRY_CONVERT(datetime2, @p3, 127)');
    expect(query.values).toEqual([
      'acct-001',
      '2026-08-01T00:00:00Z',
      '2026-09-01T00:00:00Z',
    ]);
  });

  test('filters account nodes to accounts active in the requested window', () => {
    const query = buildQuery('korenet_graph.v_nodes_account', 'account', {
      outDir: 'out',
      from_ts: '2026-08-01T00:00:00Z',
      to_ts: '2026-09-01T00:00:00Z',
    });

    expect(query.text).toContain('natural_key IN');
    expect(query.text).toContain('korenet_graph.v_nodes_posting');
    expect(query.text).toContain(`JSON_VALUE(props, '$.account_id')`);
  });

  test('rejects incomplete or inverted time windows', () => {
    expect(() => validateOptions({ outDir: 'out', from_ts: '2026-08-01T00:00:00Z' })).toThrow(
      'must be supplied together',
    );
    expect(() =>
      validateOptions({
        outDir: 'out',
        from_ts: '2026-09-01T00:00:00Z',
        to_ts: '2026-08-01T00:00:00Z',
      }),
    ).toThrow('from_ts before to_ts');
  });
});
