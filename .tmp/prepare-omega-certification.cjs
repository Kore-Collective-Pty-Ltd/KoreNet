const fs = require('node:fs');
const os = require('node:os');
const cp = require('node:child_process');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const env = { ...process.env };
delete env.GIT_INDEX_FILE;
function git(args, options = {}) {
  const result = cp.spawnSync('git', args, { cwd: root, env, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024, ...options });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout.trim();
}
const base = git(['rev-parse', 'origin/main']);
const files = ['Scripts/generate_omega_certification.py', 'tests/test_omega_certification.py'];
const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'omega-certification-'));
const indexFile = path.join(directory, 'publication.index');
const isolatedEnv = { ...env, GIT_INDEX_FILE: indexFile };
git(['read-tree', base], { env: isolatedEnv });
for (const file of files) {
  const prior = cp.execFileSync('git', ['show', `${base}:${file}`], { cwd: root, env, maxBuffer: 32 * 1024 * 1024 });
  let content = fs.readFileSync(path.join(root, file), 'utf8').replace(/\r\n/g, '\n');
  if (prior.includes(Buffer.from('\r\n'))) content = content.replace(/\n/g, '\r\n');
  const destination = path.join(directory, path.basename(file));
  fs.writeFileSync(destination, content);
  const blob = git(['hash-object', '-w', '--no-filters', destination]);
  git(['update-index', '--add', '--cacheinfo', `100644,${blob},${file}`], { env: isolatedEnv });
}
const tree = git(['write-tree'], { env: isolatedEnv });
assert.deepEqual(git(['diff', '--name-only', base, tree]).split('\n').sort(), [...files].sort());
for (const line of git(['diff', '--numstat', base, tree]).split('\n')) {
  const [added, removed] = line.split('\t').map(Number);
  assert(added < 200 && removed < 60, `Unexpected churn: ${line}`);
}
fs.writeFileSync(path.join(root, '.tmp/omega-certification-publication.json'), JSON.stringify({ base, tree, directory, files }, null, 2));
console.log(JSON.stringify({ base, tree, files }));
console.log(git(['diff', '--stat', base, tree]));
