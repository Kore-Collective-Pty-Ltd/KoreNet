const fs = require('node:fs');
const cp = require('node:child_process');
const path = require('node:path');
const os = require('node:os');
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
const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'korenation-mcp-release-'));
const files = [
  'Tools/mcp-koreops-server/src/index.ts',
  'Tools/mcp-koreops-server/src/readiness.test.ts',
  'Tools/mcp-koreops-server/src/tools.test.ts',
  'Tools/mcp-koreops-server/src/tools.json',
  'Scripts/generate-korenation-mcp-branding.ps1',
  'Tools/mcp-contract-tests/read-only-paths.cjs',
  'assets/branding/korenation_branding_full_transparent.png',
];
for (const service of ['koreops', 'korebridge', 'onekore']) {
  files.push(`Tools/mcp-${service}-server/src/branding.json`);
  if (service !== 'koreops') files.push(`Tools/mcp-${service}-server/src/index.ts`, `Tools/mcp-${service}-server/package.json`);
}
const archive = path.join(directory, 'source.tar');
git(['archive', '--format=tar', `--output=${archive}`, base,
  'Tools/mcp-koreops-server', 'Tools/mcp-korebridge-server', 'Tools/mcp-onekore-server', 'assets/branding']);
assert.equal(cp.spawnSync('tar', ['-xf', archive, '-C', directory]).status, 0);
const indexFile = path.join(directory, 'publication.index');
const isolatedEnv = { ...env, GIT_INDEX_FILE: indexFile };
git(['read-tree', base], { env: isolatedEnv });
for (const file of files) {
  const destination = path.join(directory, file);
  fs.mkdirSync(path.dirname(destination), { recursive: true });
  const exists = git(['ls-tree', base, '--', file]);
  const prior = exists ? cp.execFileSync('git', ['show', `${base}:${file}`], { cwd: root, env }) : Buffer.alloc(0);
  let content = fs.readFileSync(path.join(root, file));
  if (!file.endsWith('.png')) {
    content = content.toString('utf8').replace(/\r\n/g, '\n');
    if (prior.includes(Buffer.from('\r\n'))) content = content.replace(/\n/g, '\r\n');
  }
  fs.writeFileSync(destination, content);
  const blob = git(['hash-object', '-w', '--no-filters', destination]);
  git(['update-index', '--add', '--cacheinfo', `100644,${blob},${file}`], { env: isolatedEnv });
}
for (const service of ['koreops', 'korebridge', 'onekore'])
  fs.symlinkSync(path.join(root, `Tools/mcp-${service}-server/node_modules`), path.join(directory, `Tools/mcp-${service}-server/node_modules`), 'junction');
const tree = git(['write-tree'], { env: isolatedEnv });
const changed = git(['diff', '--name-only', base, tree]).split('\n');
assert(changed.every(file => files.includes(file)));
const state = { base, tree, directory, files: changed, branch: 'fix/korenation-mcp-brand-boundaries-20260912' };
fs.writeFileSync(path.join(root, '.tmp/mcp-brand-publication.json'), JSON.stringify(state, null, 2));
console.log(JSON.stringify(state));
console.log(git(['diff', '--stat', base, tree]));