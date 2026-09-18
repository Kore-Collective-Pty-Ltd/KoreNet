const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const assert = require('node:assert/strict');
const root = 'C:/Code/korenetnew';
const manifestPath = path.join(root, '.tmp/inward-pr-candidate.json');
const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
const env = { ...process.env, GIT_INDEX_FILE: path.join(manifest.candidate, 'isolated.index') };
const git = (...args) => cp.execFileSync('git', ['-C', root, ...args], { env, encoding: 'utf8', maxBuffer: 20 * 1024 * 1024 }).trim();
git('read-tree', manifest.base);
for (const file of manifest.files) {
  const existing = git('ls-tree', manifest.base, '--', file);
  const mode = existing ? existing.split(' ')[0] : '100644';
  const blob = git('hash-object', '-w', '--no-filters', path.join(manifest.candidate, file));
  git('update-index', '--add', '--cacheinfo', `${mode},${blob},${file}`);
}
manifest.tree = git('write-tree');
const changed = git('diff', '--name-only', manifest.base, manifest.tree).split('\n');
assert.deepEqual(changed.sort(), [...manifest.files].sort());
const stats = git('diff', '--numstat', manifest.base, manifest.tree);
const indexStat = stats.split('\n').find(line => line.endsWith('\tTools/runbook-executor/src/index.ts')).split('\t');
assert.ok(Number(indexStat[0]) < 80 && Number(indexStat[1]) < 3, 'Unexpected executor index changes');
assert.ok(stats.includes('1\t0\tTools/runbook-executor/Dockerfile'), 'Unexpected Dockerfile changes');
console.log(git('diff', '--stat', manifest.base, manifest.tree));
console.log(git('diff', manifest.base, manifest.tree, '--', 'Tools/runbook-executor/src/index.ts', 'Tools/runbook-executor/Dockerfile'));
fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2));