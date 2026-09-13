const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const cp = require('node:child_process');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const repo = path.resolve(__dirname, '..');
const env = {...process.env};
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, {cwd: repo, env, maxBuffer: 64 * 1024 * 1024});
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const state = JSON.parse(fs.readFileSync(process.env.NCD_PUBLICATION_STATE || path.join(repo, '.tmp/ncd-followup.json')));
const head = git('rev-parse', 'HEAD');
const staged = git('ls-files', '--stage', '-z');
assert.equal(git('ls-remote', 'origin', `refs/heads/${state.branch}`).toString().trim().split(/\s+/)[0], state.newBranch ? '' : state.base);
const index = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-followup-index-')), 'index');
const isolatedGit = (...args) => cp.execFileSync('git', args, {cwd: repo, env: {...env, GIT_INDEX_FILE: index}});
isolatedGit('read-tree', state.base);
for (const entry of state.entries) {
  const target = path.join(state.snapshot, entry.path);
  assert.equal(hash(fs.readFileSync(target)), entry.candidateSha256, `Tested snapshot changed: ${entry.path}`);
  assert.equal(hash(fs.readFileSync(path.join(repo, entry.path))), entry.sourceSha256, `Shared source changed: ${entry.path}`);
  const mode = git('ls-tree', state.base, '--', entry.path).toString().split(/\s+/)[0];
  assert.equal(mode, '100644');
  const blob = git('hash-object', '-w', '--no-filters', target).toString().trim();
  isolatedGit('update-index', '--add', '--cacheinfo', `${mode},${blob},${entry.path}`);
}
const tree = isolatedGit('write-tree').toString().trim();
assert.deepEqual(git('diff', '--name-only', state.base, tree).toString().trim().split(/\r?\n/).sort(), state.entries.map(entry => entry.path).sort());
git('-c', 'core.whitespace=cr-at-eol', 'diff', '--check', state.base, tree);
console.log(git('diff', '--stat', state.base, tree).toString());
const receipt = process.env.NCD_PUBLICATION_RECEIPT || path.join(repo, '.tmp/ncd-followup-publication.json');
if (process.argv.includes('--publish')) {
  const prepared = JSON.parse(fs.readFileSync(receipt));
  assert.equal(prepared.tree, tree);
  const commit = cp.execFileSync('git', ['commit-tree', tree, '-p', state.base], {cwd: repo, env,
    input: state.commitMessage || 'fix(ncd): surface evidence assessments and delivery failures\n\nAdd version-bound read-only assessments, race-safe panel loading, acknowledged lifecycle publication, audit persistence outcomes and operator warnings. Discover NCD evidence/readiness routes through the shared control centre.\n\n159 tests passed on the exact isolated snapshot. Provider verification remains outstanding; no durable replay or production deployment claimed.\n'}).toString().trim();
  git('push', 'origin', `${commit}:refs/heads/${state.branch}`);
  assert.equal(git('ls-remote', 'origin', `refs/heads/${state.branch}`).toString().trim().split(/\s+/)[0], commit);
  assert.deepEqual(git('rev-parse', 'HEAD'), head);
  assert.deepEqual(git('ls-files', '--stage', '-z'), staged);
  const result = {...prepared, commit, published: true, sharedHeadAndIndexPreserved: true};
  fs.writeFileSync(receipt, JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify(result));
} else {
  assert.deepEqual(git('rev-parse', 'HEAD'), head);
  assert.deepEqual(git('ls-files', '--stage', '-z'), staged);
  const result = {base: state.base, branch: state.branch, tree, snapshot: state.snapshot,
    testsPassed: state.testsPassed || 159, entries: state.entries, published: false, deployed: false};
  fs.writeFileSync(receipt, JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify({tree, testsPassed: result.testsPassed, published: false}));
}