import { buildQuery, resolveSqlConfig, toJsonLine, validateOptions } from '../export-ledger-graph';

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
    expect(query.text).toContain('CONVERT(datetimeoffset, @p2)');
    expect(query.text).toContain('CONVERT(datetimeoffset, @p3)');
    expect(query.text).toContain(`TRY_CONVERT(datetimeoffset, JSON_VALUE(props, '$.occurred_at'))`);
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

  test('emits T-SQL only: no PostgreSQL operators, casts or positional markers', () => {
    const query = buildQuery('korenet_graph.v_nodes_tx', 'transaction', {
      outDir: 'out',
      account_id: 'acct-001',
      from_ts: '2026-08-01T00:00:00Z',
      to_ts: '2026-09-01T00:00:00Z',
    });
    expect(query.text).not.toMatch(/->>|::|\$\d/);
    expect(query.text).toMatch(/ORDER BY 1$/);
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

describe('LedgerGraph JSONL serialization', () => {
  test('splices FOR JSON props verbatim so large cent amounts stay exact', () => {
    const props = '{"entry_id":"e-1","amount_cents":9007199254740993123,"currency":"USD"}';
    const line = toJsonLine(
      { node_id: 'ABCDEF12-3456-7890-ABCD-EF1234567890', node_type: 'POSTING', natural_key: 'e-1', props },
      new Set(['node_id']),
    );
    expect(line).toBe(
      '{"node_id":"abcdef12-3456-7890-abcd-ef1234567890","node_type":"POSTING","natural_key":"e-1",' +
        '"props":{"entry_id":"e-1","amount_cents":9007199254740993123,"currency":"USD"}}',
    );
  });

  test('fails closed on malformed props JSON', () => {
    expect(() => toJsonLine({ props: '{not json' })).toThrow();
  });
});

describe('Azure SQL connection resolution', () => {
  test('maps an AAD-default connection string onto tedious workload identity', () => {
    const config = resolveSqlConfig({
      KORENET_SQL_CONNECTION_STRING:
        'Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;Authentication=Active Directory Default;Encrypt=True',
    });
    expect(config).toEqual(expect.objectContaining({ server: 'example.database.windows.net', port: 1433, database: 'KoreNetProd' }));
    expect(config.authentication?.type).toBe('azure-active-directory-default');
    expect(config.options).toEqual(expect.objectContaining({ encrypt: true, trustServerCertificate: false }));
  });

  test('refuses connection strings that weaken TLS', () => {
    expect(() =>
      resolveSqlConfig({
        KORENET_SQL_CONNECTION_STRING: 'Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;TrustServerCertificate=True',
      }),
    ).toThrow('must not weaken TLS');
  });

  test('fails closed when nothing is configured', () => {
    expect(() => resolveSqlConfig({})).toThrow('Azure SQL is not configured');
  });
});
