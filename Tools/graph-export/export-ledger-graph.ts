import { once } from 'events';
import { createWriteStream, mkdirSync } from 'fs';
import sql from 'mssql';

export interface ExportOptions {
  account_id?: string;
  from_ts?: string;
  to_ts?: string;
  outDir: string;
}

export interface ExportQuery {
  text: string;
  values: string[];
}

type FilterKind = 'account' | 'transaction' | 'posting' | 'edge';
type GraphView =
  | 'korenet_graph.v_nodes_account'
  | 'korenet_graph.v_nodes_tx'
  | 'korenet_graph.v_nodes_posting'
  | 'korenet_graph.v_edges_tx_posting'
  | 'korenet_graph.v_edges_posting_account';

type Row = Record<string, unknown>;

const NODE_VIEWS = [
  { view: 'korenet_graph.v_nodes_account', file: 'nodes_account.jsonl', filter: 'account' },
  { view: 'korenet_graph.v_nodes_tx', file: 'nodes_tx.jsonl', filter: 'transaction' },
  { view: 'korenet_graph.v_nodes_posting', file: 'nodes_posting.jsonl', filter: 'posting' },
] as const;

const EDGE_VIEWS = [
  { view: 'korenet_graph.v_edges_tx_posting', file: 'edges_tx_posting.jsonl', filter: 'edge' },
  { view: 'korenet_graph.v_edges_posting_account', file: 'edges_posting_account.jsonl', filter: 'edge' },
] as const;

const ALLOWED_VIEWS = new Set<GraphView>([...NODE_VIEWS, ...EDGE_VIEWS].map(({ view }) => view));

// Azure SQL views expose `props` as FOR JSON text (NVARCHAR); JSON_VALUE is the
// T-SQL equivalent of the retired `props->>'key'` operator.
const prop = (key: string): string => `JSON_VALUE(props, '$.${key}')`;
const param = (index: number): string => `@p${index}`;

export function validateOptions(opts: ExportOptions): void {
  if (!opts.outDir.trim()) throw new Error('outDir is required');
  if ((opts.from_ts && !opts.to_ts) || (!opts.from_ts && opts.to_ts)) {
    throw new Error('from_ts and to_ts must be supplied together');
  }
  if (opts.from_ts && opts.to_ts) {
    const from = Date.parse(opts.from_ts);
    const to = Date.parse(opts.to_ts);
    if (!Number.isFinite(from) || !Number.isFinite(to) || from >= to) {
      throw new Error('from_ts and to_ts must be valid timestamps with from_ts before to_ts');
    }
  }
}

export function buildQuery(view: GraphView, filter: FilterKind, opts: ExportOptions): ExportQuery {
  if (!ALLOWED_VIEWS.has(view)) throw new Error(`Unsupported LedgerGraph view: ${view}`);
  const values: string[] = [];
  const predicates: string[] = [];

  if (opts.account_id) {
    values.push(opts.account_id);
    if (filter === 'account') predicates.push(`natural_key = ${param(values.length)}`);
    if (filter === 'transaction') {
      predicates.push(
        `natural_key IN (` +
          `SELECT ${prop('transaction_id')} FROM korenet_graph.v_nodes_posting ` +
          `WHERE ${prop('account_id')} = ${param(values.length)} AND ${prop('transaction_id')} IS NOT NULL` +
        `)`,
      );
    }
    if (filter === 'posting') predicates.push(`${prop('account_id')} = ${param(values.length)}`);
    if (filter === 'edge') predicates.push(`${prop('account_id')} = ${param(values.length)}`);
  }

  if (opts.from_ts && opts.to_ts) {
    values.push(opts.from_ts, opts.to_ts);
    const occurredAt = `TRY_CONVERT(datetimeoffset, ${prop('occurred_at')})`;
    const timestampPredicate =
      `${occurredAt} >= CONVERT(datetimeoffset, ${param(values.length - 1)}) ` +
      `AND ${occurredAt} < CONVERT(datetimeoffset, ${param(values.length)})`;
    if (filter === 'account') {
      predicates.push(
        `natural_key IN (` +
          `SELECT ${prop('account_id')} FROM korenet_graph.v_nodes_posting WHERE ${timestampPredicate}` +
        `)`,
      );
    } else {
      predicates.push(timestampPredicate);
    }
  }

  return {
    text: `SELECT * FROM ${view}${predicates.length ? ` WHERE ${predicates.join(' AND ')}` : ''} ORDER BY 1`,
    values,
  };
}

const PROPS_SENTINEL = '\u0000__korenet_graph_props__\u0000';

/**
 * Serialize one view row as a JSON line. `props` arrives as FOR JSON text; it is
 * spliced in verbatim (never JSON.parse'd) so cent amounts and other numerics
 * keep their exact database representation. uniqueidentifier columns are
 * lower-cased to match the canonical RFC 4122 text form of the prior export.
 */
export function toJsonLine(row: Row, uuidColumns: ReadonlySet<string> = new Set()): string {
  const out: Row = {};
  let rawProps: string | undefined;
  for (const [key, value] of Object.entries(row)) {
    if (key === 'props' && typeof value === 'string') {
      JSON.parse(value); // fail closed on malformed JSON; result intentionally discarded
      rawProps = value;
      out[key] = PROPS_SENTINEL;
    } else if (uuidColumns.has(key) && typeof value === 'string') {
      out[key] = value.toLowerCase();
    } else {
      out[key] = value;
    }
  }
  const line = JSON.stringify(out);
  return rawProps === undefined ? line : line.replace(JSON.stringify(PROPS_SENTINEL), () => rawProps as string);
}

async function writeJsonLines(path: string, rows: Row[], uuidColumns: ReadonlySet<string>): Promise<void> {
  const stream = createWriteStream(path, { encoding: 'utf8' });
  for (const row of rows) {
    if (!stream.write(`${toJsonLine(row, uuidColumns)}\n`)) await once(stream, 'drain');
  }
  stream.end();
  await once(stream, 'finish');
}

function parseAdoConnectionString(connStr: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of connStr.split(';')) {
    const idx = part.indexOf('=');
    if (idx <= 0) continue;
    out[part.slice(0, idx).trim().toLowerCase()] = part.slice(idx + 1).trim();
  }
  return out;
}

/**
 * Resolve the Azure SQL connection (modelled on Tools/mcp-sql-server):
 * SQL_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING, or SQL_SERVER +
 * SQL_DATABASE with Entra Workload Identity (DefaultAzureCredential via tedious).
 */
export function resolveSqlConfig(env: NodeJS.ProcessEnv = process.env): sql.config {
  const connStr = env['SQL_CONNECTION_STRING'] ?? env['KORENET_SQL_CONNECTION_STRING'];
  const options = { encrypt: true, trustServerCertificate: false, appName: 'korenet-ledger-graph-export' };
  if (!connStr) {
    const server = env['SQL_SERVER'];
    const database = env['SQL_DATABASE'];
    if (!server || !database) {
      throw new Error('Azure SQL is not configured: set KORENET_SQL_CONNECTION_STRING or SQL_SERVER/SQL_DATABASE');
    }
    return {
      server, database, port: parseInt(env['SQL_PORT'] ?? '1433', 10), options,
      authentication: { type: 'azure-active-directory-default', options: {} },
    };
  }
  const kv = parseAdoConnectionString(connStr);
  const serverEntry = (kv['server'] ?? kv['data source'] ?? kv['addr'] ?? '').replace(/^tcp:/i, '');
  const [server, portText] = serverEntry.split(',');
  const database = kv['database'] ?? kv['initial catalog'] ?? '';
  if (!server || !database) throw new Error('SQL connection string is missing Server/Database');
  if ((kv['trustservercertificate'] ?? 'false').toLowerCase() === 'true' || (kv['encrypt'] ?? 'true').toLowerCase() === 'false') {
    throw new Error('SQL connection string must not weaken TLS');
  }
  const port = parseInt(portText ?? '1433', 10);
  const auth = (kv['authentication'] ?? '').toLowerCase();
  const user = kv['user id'] ?? kv['uid'];
  const password = kv['password'] ?? kv['pwd'];
  if (auth.includes('service principal')) {
    const tenantId = kv['tenant id'] ?? env['AZURE_TENANT_ID'];
    if (!user || !password || !tenantId) {
      throw new Error('Active Directory Service Principal auth requires User Id, Password and AZURE_TENANT_ID');
    }
    return {
      server, port, database, options,
      authentication: {
        type: 'azure-active-directory-service-principal-secret',
        options: { clientId: user, clientSecret: password, tenantId },
      },
    };
  }
  if (auth.startsWith('active directory') || (!user && !password)) {
    return {
      server, port, database, options,
      authentication: { type: 'azure-active-directory-default', options: {} },
    };
  }
  return { server, port, database, options, user, password };
}

export async function exportLedgerGraph(opts: ExportOptions): Promise<void> {
  validateOptions(opts);
  mkdirSync(opts.outDir, { recursive: true });
  const pool = await new sql.ConnectionPool(resolveSqlConfig()).connect();

  try {
    // Read-only export: one transaction across all views; nothing is written
    // and the transaction is committed with no changes (parity with the prior
    // BEGIN READ ONLY / COMMIT envelope).
    const transaction = new sql.Transaction(pool);
    await transaction.begin(sql.ISOLATION_LEVEL.READ_COMMITTED);
    try {
      for (const { view, file, filter } of [...NODE_VIEWS, ...EDGE_VIEWS]) {
        const query = buildQuery(view, filter, opts);
        const request = new sql.Request(transaction);
        query.values.forEach((value, index) => request.input(`p${index + 1}`, sql.NVarChar(4000), value));
        const result = await request.query<Row>(query.text);
        const uuidColumns = new Set(
          Object.entries(result.recordset.columns ?? {})
            .filter(([, meta]) => meta.type === sql.UniqueIdentifier)
            .map(([name]) => name),
        );
        await writeJsonLines(`${opts.outDir}/${file}`, result.recordset, uuidColumns);
      }
      await transaction.commit();
    } catch (error) {
      await transaction.rollback().catch(() => undefined);
      throw error;
    }
  } finally {
    await pool.close();
  }
}

if (require.main === module) {
  const [,, outDir, account_id, from_ts, to_ts] = process.argv;
  exportLedgerGraph({
    outDir: outDir || '.',
    account_id,
    from_ts,
    to_ts,
  }).then(() => {
    console.log('Export complete.');
  }).catch((error: unknown) => {
    console.error(error instanceof Error ? error.message : String(error));
    process.exit(1);
  });
}
