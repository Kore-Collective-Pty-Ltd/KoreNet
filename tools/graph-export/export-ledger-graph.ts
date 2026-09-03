import { once } from 'events';
import { createWriteStream, mkdirSync } from 'fs';
import { Client, QueryResultRow } from 'pg';

export interface ExportOptions {
  account_id?: string;
  from_ts?: string;
  to_ts?: string;
  outDir: string;
}

interface ExportQuery {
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
    if (filter === 'account') predicates.push(`natural_key = $${values.length}`);
    if (filter === 'transaction') {
      predicates.push(
        `natural_key IN (` +
          `SELECT props->>'transaction_id' FROM korenet_graph.v_nodes_posting ` +
          `WHERE props->>'account_id' = $${values.length} AND props->>'transaction_id' IS NOT NULL` +
        `)`,
      );
    }
    if (filter === 'posting') predicates.push(`props->>'account_id' = $${values.length}`);
    if (filter === 'edge') predicates.push(`props->>'account_id' = $${values.length}`);
  }

  if (opts.from_ts && opts.to_ts) {
    values.push(opts.from_ts, opts.to_ts);
    const timestampPredicate =
      `(props->>'occurred_at')::timestamptz >= $${values.length - 1}::timestamptz ` +
      `AND (props->>'occurred_at')::timestamptz < $${values.length}::timestamptz`;
    if (filter === 'account') {
      predicates.push(
        `natural_key IN (` +
          `SELECT props->>'account_id' FROM korenet_graph.v_nodes_posting WHERE ${timestampPredicate}` +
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

async function writeJsonLines(path: string, rows: QueryResultRow[]): Promise<void> {
  const stream = createWriteStream(path, { encoding: 'utf8' });
  for (const row of rows) {
    if (!stream.write(`${JSON.stringify(row)}\n`)) await once(stream, 'drain');
  }
  stream.end();
  await once(stream, 'finish');
}

export async function exportLedgerGraph(opts: ExportOptions): Promise<void> {
  validateOptions(opts);
  mkdirSync(opts.outDir, { recursive: true });
  const client = new Client();
  await client.connect();

  try {
    await client.query('BEGIN READ ONLY');
    for (const { view, file, filter } of [...NODE_VIEWS, ...EDGE_VIEWS]) {
      const query = buildQuery(view, filter, opts);
      const result = await client.query(query);
      await writeJsonLines(`${opts.outDir}/${file}`, result.rows);
    }
    await client.query('COMMIT');
  } catch (error) {
    await client.query('ROLLBACK');
    throw error;
  } finally {
    await client.end();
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
