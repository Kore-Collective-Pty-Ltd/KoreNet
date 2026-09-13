const fs = require('node:fs');
const cp = require('node:child_process');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const env = {...process.env};
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, {env, maxBuffer: 64 * 1024 * 1024});
const state = JSON.parse(fs.readFileSync('.tmp/ncd-brand-release-adadda76.json'));
const head = git('rev-parse', 'HEAD');
const staged = git('ls-files', '--stage', '-z');
const branch = 'feat/ncd-korenation-logo-seal-release';
const index = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-brand-index-')), 'index');
const isolatedGit = (...args) => cp.execFileSync('git', args, {env: {...env, GIT_INDEX_FILE: index}});
isolatedGit('read-tree', state.base);
const hashes = {};
for (const file of state.files) {
  const target = path.join(state.snapshot, file);
  const parent = git('show', `${state.base}:${file}`);
  let text = fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n');
  if (parent.includes(Buffer.from('\r\n'))) text = text.replace(/\n/g, '\r\n');
  const bytes = Buffer.from(text);
  hashes[file] = crypto.createHash('sha256').update(bytes).digest('hex');
  const blob = cp.execFileSync('git', ['hash-object', '-w', '--stdin', '--no-filters'], {env, input: bytes}).toString().trim();
  isolatedGit('update-index', '--add', '--cacheinfo', `100644,${blob},${file}`);
}
const tree = isolatedGit('write-tree').toString().trim();
assert.deepEqual(git('diff', '--name-only', state.base, tree).toString().trim().split(/\r?\n/).sort(), [...state.files].sort());
git('-c', 'core.whitespace=cr-at-eol', 'diff', '--check', state.base, tree);
console.log(git('diff', '--stat', state.base, tree).toString());
const receipt = '.tmp/ncd-brand-release-publication-adadda76.json';
if (process.argv.includes('--publish')) {
  const prepared = JSON.parse(fs.readFileSync(receipt));
  assert.equal(tree, prepared.tree);
  assert.deepEqual(hashes, prepared.hashes);
  assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim(), '');
  const commit = cp.execFileSync('git', ['commit-tree', tree, '-p', state.base], {env,
    input: 'feat(ncd): complete KoreNation logo and seal branding\n\nPreserve merged audit and evidence controls. Package supplied logo and seal, add allow-listed image serving and crest favicon. 169 offline tests passed; desktop/mobile image loading and bounds checked. No certification, financial execution or deployment claims.\n'}).toString().trim();
  git('push', 'origin', `${commit}:refs/heads/${branch}`);
  assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim().split(/\s+/)[0], commit);
  assert.deepEqual(git('rev-parse', 'HEAD'), head);
  assert.deepEqual(git('ls-files', '--stage', '-z'), staged);
  const result = {...prepared, commit, published: true, sharedHeadAndIndexPreserved: true};
  fs.writeFileSync(receipt, JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result));
} else {
  fs.writeFileSync(receipt, JSON.stringify({...state, branch, tree, hashes, testsPassed:169, published:false, deployed:false}, null, 2));
  console.log(JSON.stringify({tree, branch, published:false}));
}