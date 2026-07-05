import { Client } from 'pg';
import { createWriteStream } from 'fs';
import crypto from 'crypto';

interface ExportOptions {
  bank_bic?: string;
  from_ts?: string;
  to_ts?: string;
  outDir: string;
}

function deterministicEdgeId(from_type: string, from_key: string, edge_type: string, to_type: string, to_key: string): string {
  const hash = crypto.createHash('sha256');
  hash.update(`${from_type}|${from_key}|${edge_type}|${to_type}|${to_key}`);
  return hash.digest('hex');
}

async function exportLedgerGraph(opts: ExportOptions) {
  const client = new Client();
  await client.connect();

  const bankFilter = opts.bank_bic ? `WHERE upper(bank_bic) = upper('${opts.bank_bic}')` : '';
  const txTimeFilter = opts.from_ts && opts.to_ts ? `WHERE occurred_at >= '${opts.from_ts}' AND occurred_at < '${opts.to_ts}'` : '';

  // Export nodes
  const nodeViews = [
    { view: 'korenet_graph.v_nodes_bank', file: 'nodes_bank.jsonl' },
    { view: 'korenet_graph.v_nodes_account', file: 'nodes_account.jsonl' },
    { view: 'korenet_graph.v_nodes_tx', file: 'nodes_tx.jsonl', timeFilter: txTimeFilter },
    { view: 'korenet_graph.v_nodes_posting', file: 'nodes_posting.jsonl' }
  ];

  for (const { view, file, timeFilter } of nodeViews) {
    let q = `SELECT * FROM ${view}`;
    if (view === 'korenet_graph.v_nodes_bank' && opts.bank_bic) q += ` ${bankFilter}`;
    if (view === 'korenet_graph.v_nodes_tx' && txTimeFilter) q += ` ${txTimeFilter}`;
    const res = await client.query(q);
    const ws = createWriteStream(`${opts.outDir}/${file}`);
    for (const row of res.rows) ws.write(JSON.stringify(row) + '\n');
    ws.end();
  }

  // Export edges
  const edgeViews = [
    { view: 'korenet_graph.v_edges_tx_posting', file: 'edges_tx_posting.jsonl' },
    { view: 'korenet_graph.v_edges_posting_account', file: 'edges_posting_account.jsonl' }
  ];
  for (const { view, file } of edgeViews) {
    let q = `SELECT * FROM ${view}`;
    const res = await client.query(q);
    const ws = createWriteStream(`${opts.outDir}/${file}`);
    for (const row of res.rows) {
      // Overwrite edge_id with deterministic hash
      row.edge_id = deterministicEdgeId(row.from_type, row.from_key, row.edge_type, row.to_type, row.to_key);
      ws.write(JSON.stringify(row) + '\n');
    }
    ws.end();
  }

  await client.end();
}

// CLI usage
if (require.main === module) {
  const [,, outDir, bank_bic, from_ts, to_ts] = process.argv;
  exportLedgerGraph({
    outDir: outDir || '.',
    bank_bic,
    from_ts,
    to_ts
  }).then(() => {
    console.log('Export complete.');
  }).catch(e => {
    console.error(e);
    process.exit(1);
  });
}
