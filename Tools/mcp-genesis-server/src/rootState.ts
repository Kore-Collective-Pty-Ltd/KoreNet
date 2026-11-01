type ReadQuery = (text: string, parameters: unknown[]) => Promise<{ rows: Record<string, unknown>[] }>;

export async function readGenesisRoot(
  query: ReadQuery,
  schema: string,
  correlationId: string,
) {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(schema)) throw new Error('Invalid Genesis evidence schema');
  const identity = await query(
    "SELECT DB_NAME() AS databaseName, CONVERT(nvarchar(128), SERVERPROPERTY('ServerName')) AS serverName", [],
  );
  const databaseName = identity.rows[0]?.['databaseName'];
  const serverName = identity.rows[0]?.['serverName'];
  if (typeof databaseName !== 'string' || !databaseName
      || typeof serverName !== 'string' || !serverName) {
    throw new Error('Genesis SQL database identity could not be established');
  }
  const anchors = `"${schema}"."anchors"`;
  const root = await query(`SELECT * FROM ${anchors} WHERE block_height = 0`, []);
  const head = await query(`SELECT block_height, content_hash, created_at FROM ${anchors} ORDER BY block_height DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY`, []);
  const total = await query(`SELECT COUNT_BIG(*) AS c FROM ${anchors}`, []);
  const count = total.rows[0]?.['c'];
  if (!(typeof count === 'string' && /^[0-9]+$/.test(count))
      && !(typeof count === 'number' && Number.isSafeInteger(count) && count >= 0)) {
    throw new Error('Genesis evidence-anchor count is unavailable or invalid');
  }
  return {
    eventType: 'genesis.evidenceRoot.read',
    correlationId,
    causationId: correlationId,
    timestampUtc: new Date().toISOString(),
    root: root.rows[0] ?? null,
    head: head.rows[0] ?? null,
    totalAnchors: count,
    chainScope: 'evidence-anchor-hash-chain' as const,
    isEvmChainState: false,
    storage: { provider: 'azure-sql', serverName, databaseName, schema },
  };
}
