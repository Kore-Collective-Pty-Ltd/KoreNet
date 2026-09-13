const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const cp = require('node:child_process');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
function git(args, options = {}) {
  const result = cp.spawnSync('git', args, { cwd: root, encoding: 'utf8', maxBuffer: 16 * 1024 * 1024, ...options });
  if (result.status !== 0) throw new Error(result.stderr || 'Git failed');
  return result.stdout;
}
const base = git(['rev-parse', 'origin/main']).trim();
const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'koreops-lifecycle-'));
const files = [
  'Tools/runbook-executor/src/koreopsCredentialRunbook.ts',
  'Tools/runbook-executor/src/koreopsCredentialRunbook.test.ts',
  'Tools/runbook-executor/src/koreopsReadonlyRunbook.ts',
  'Tools/runbook-executor/src/koreopsReadonlyRunbook.test.ts',
  'config/runbooks/RB-KOREOPS-CREDENTIAL-PROVISION-001.yaml',
  'config/runbooks/RB-KOREOPS-READONLY-ROLLOUT-001.yaml',
  'docs/runbooks/koreops-postgres-lookup-repair.md',
  'Tools/mcp-koreops-server/package.json',
  'Tools/mcp-koreops-server/Dockerfile',
  'Tools/mcp-koreops-server/src/index.ts',
  'Tools/mcp-koreops-server/src/readiness.test.ts',
];
const archive = path.join(directory, 'source.tar');
git(['archive', '--format=tar', `--output=${archive}`, base, 'Tools/runbook-executor', 'Tools/mcp-koreops-server', 'config/runbooks', 'Scripts/deploy/stage-runbook-executor-context.ps1', 'docs/runbooks/koreops-postgres-lookup-repair.md']);
const extraction = cp.spawnSync('tar', ['-xf', archive, '-C', directory], { encoding: 'utf8' });
assert.equal(extraction.status, 0, extraction.stderr);
function writeMatchingBase(relative, content) {
  const original = git(['show', `${base}:${relative}`]);
  const normalized = content.replace(/\r\n/g, '\n');
  fs.writeFileSync(path.join(directory, relative), original.includes('\r\n') ? normalized.replace(/\n/g, '\r\n') : normalized);
}
for (const relative of files) writeMatchingBase(relative, fs.readFileSync(path.join(root, relative), 'utf8'));
const indexPath = 'Tools/runbook-executor/src/index.ts';
let baseline = git(['show', `${base}:${indexPath}`]);
const local = fs.readFileSync(path.join(root, indexPath), 'utf8');
for (const name of ['KOREOPS_CREDENTIAL_RUNBOOK_ID', 'KOREOPS_READONLY_RUNBOOK_ID']) {
  const pattern = new RegExp(`  \\{\\r?\\n    runbookId: ${name},[\\s\\S]*?\\r?\\n  \\},`);
  const original = baseline.match(pattern), replacement = local.match(pattern);
  assert(original && replacement, `Registry block missing: ${name}`);
  baseline = baseline.replace(original[0], replacement[0]);
}
writeMatchingBase(indexPath, baseline);
files.push(indexPath);
fs.symlinkSync(path.join(root, 'Tools/runbook-executor/node_modules'), path.join(directory, 'Tools/runbook-executor/node_modules'), 'junction');
fs.symlinkSync(path.join(root, 'Tools/mcp-koreops-server/node_modules'), path.join(directory, 'Tools/mcp-koreops-server/node_modules'), 'junction');
const indexFile = path.join(directory, 'publication.index');
const environment = { ...process.env, GIT_INDEX_FILE: indexFile };
git(['read-tree', base], { env: environment });
for (const relative of files) {
  const blob = git(['hash-object', '-w', '--no-filters', path.join(directory, relative)]).trim();
  git(['update-index', '--add', '--cacheinfo', `100644,${blob},${relative}`], { env: environment });
}
const tree = git(['write-tree'], { env: environment }).trim();
const changed = git(['diff', '--name-only', base, tree]).trim().split('\n');
assert.deepEqual(changed.sort(), [...files].sort());
const stat = git(['diff', '--stat', base, tree]);
const counts = git(['diff', '--numstat', base, tree]).trim().split('\n');
assert(counts.every(line => Number(line.split('\t')[0]) < 250 && Number(line.split('\t')[1]) < 180), 'Unexpected whole-file churn');
const state = { base, tree, directory, files, branch: 'fix/koreops-credential-lifecycle-20260912' };
fs.writeFileSync(path.join(root, '.tmp/koreops-lifecycle-publication.json'), JSON.stringify(state, null, 2));
console.log(JSON.stringify(state));
console.log(stat);