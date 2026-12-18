// Bundles each KoreNet MCP server into a single self-contained .cjs so the
// desktop installer needs no per-server node_modules. The bundles are spawned
// at runtime via Electron's embedded Node (ELECTRON_RUN_AS_NODE=1), so the
// packaged app requires no system Node install.
import esbuild from 'esbuild';
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const appDir = path.resolve(__dirname, '..');
const repoRoot = path.resolve(appDir, '..', '..');
const outDir = path.join(appDir, 'resources', 'mcp-servers');

// serverId -> built entry (relative to repoRoot). Kept in sync with electron/config/servers.ts.
const SERVERS = {
  korenet: 'Tools/mcp-korenet-server/dist/index.js',
  settlement: 'Tools/mcp-settlement-server/dist/index.js',
  'atomic-settlement': 'Tools/mcp-atomic-settlement-server/dist/index.js',
  ull: 'Tools/mcp-ull-server/dist/index.js',
  koreoracle: 'Tools/mcp-koreoracle-server/dist/index.js',
  payments: 'Tools/mcp-payments-server/dist/index.js',
  'control-plane': 'Tools/mcp-control-plane-server/dist/index.js',
  escrow: 'Tools/mcp-escrow-smart-contracts-server/dist/index.js',
  graph: 'Tools/mcp-graph-server/dist/index.js',
  github: 'Tools/mcp-github-server/dist/index.js',
  eventbus: 'Tools/mcp-eventbus-server/dist/index.js',
  'runbook-executor': 'Tools/runbook-executor/dist/index.js',
  // sql-mcp (Azure SQL, read-only) — replaces the retired mcp-postgres server.
  sql: 'Tools/mcp-sql-server/dist/index.js',
  'fabric-proxy': 'Tools/mcp-fabric-proxy-server/dist/index.js',
  'foundry-toolkit': 'Tools/mcp-foundry-toolkit-server/dist/index.js',
  redis: 'Tools/mcp-redis-server/dist/index.js',
  devin: 'Tools/mcp-devin-server/dist/index.js',
};

// Optional native / dynamically-loaded deps that must stay external (they are
// not needed for the observability paths and would break static bundling).
const EXTERNAL = [
  'keytar',
  '@azure/msal-node-extensions',
  'node-gyp',
  'bufferutil',
  'utf-8-validate',
];

fs.mkdirSync(outDir, { recursive: true });

const results = [];
for (const [id, rel] of Object.entries(SERVERS)) {
  const entry = path.join(repoRoot, rel);
  const outfile = path.join(outDir, `${id}.cjs`);
  if (!fs.existsSync(entry)) {
    results.push(`SKIP  ${id} (missing ${rel} — build the server first)`);
    continue;
  }
  try {
    await esbuild.build({
      entryPoints: [entry],
      bundle: true,
      platform: 'node',
      target: 'node20',
      format: 'cjs',
      outfile,
      external: EXTERNAL,
      logLevel: 'error',
      legalComments: 'none',
      minify: false,
    });
    const kb = (fs.statSync(outfile).size / 1024).toFixed(0);
    results.push(`OK    ${id} -> resources/mcp-servers/${id}.cjs (${kb} KB)`);
  } catch (err) {
    results.push(`FAIL  ${id}: ${err.message?.split('\n')[0] ?? err}`);
  }
}

// Write a manifest the runtime reads to know what was bundled.
const manifest = {
  generatedAt: new Date().toISOString(),
  servers: Object.keys(SERVERS).filter((id) => fs.existsSync(path.join(outDir, `${id}.cjs`))),
};
fs.writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 2));

console.log(results.join('\n'));
console.log(`\nBundled ${manifest.servers.length}/${Object.keys(SERVERS).length} servers into resources/mcp-servers/`);
