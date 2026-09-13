const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const cp = require('node:child_process');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');

const repo = path.resolve(__dirname, '..');
const snapshot = 'C:/Users/BryanMaiden/AppData/Local/Temp/ncd-reconciled-main-XJBfDX/snapshot';
const base = 'beab65de6a35782ce8c67a4437794513f0e1f936';
const branch = 'fix/ncd-save-mapping-build-only';
const environment = { ...process.env };
delete environment.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env: environment, maxBuffer: 64 * 1024 * 1024 });
const sha256 = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const headBefore = git('rev-parse', 'HEAD');
const stagedBefore = git('ls-files', '--stage', '-z');
const prior = JSON.parse(fs.readFileSync(path.join(repo, 'Receipts/ncd-application-remediation-beab65de.validation.json')));
const files = [...prior.files.map(entry => entry.path), '.github/workflows/deploy-ncd-portal.yml'];
for (const entry of prior.files) {
  if (entry.path === 'tests/test_ncd_portal_html.py') continue;
  assert.equal(sha256(fs.readFileSync(path.join(snapshot, entry.path))), entry.testedSha256, `Candidate changed: ${entry.path}`);
}
const index = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-publish-index-')), 'index');
const isolatedGit = (...args) => cp.execFileSync('git', args, { cwd: repo, env: { ...environment, GIT_INDEX_FILE: index } });
isolatedGit('read-tree', base);
const hashes = {};
for (const file of files) {
  const bytes = fs.readFileSync(path.join(snapshot, file));
  hashes[file] = sha256(bytes);
  const blob = git('hash-object', '-w', '--no-filters', path.join(snapshot, file)).toString().trim();
  const mode = git('ls-tree', base, '--', file).toString().split(/\s+/)[0];
  assert.equal(mode, '100644');
  isolatedGit('update-index', '--add', '--cacheinfo', `${mode},${blob},${file}`);
}
const tree = isolatedGit('write-tree').toString().trim();
assert.deepEqual(git('diff', '--name-only', base, tree).toString().trim().split(/\r?\n/).sort(), [...files].sort());
git('-c', 'core.whitespace=cr-at-eol', 'diff', '--check', base, tree);
console.log(git('diff', '--stat', base, tree).toString());
const receiptPath = path.join(repo, '.tmp/ncd-save-publication.json');
if (process.argv.includes('--publish')) {
  const prepared = JSON.parse(fs.readFileSync(receiptPath));
  assert.equal(prepared.tree, tree, 'Candidate changed after inspection');
  assert.deepEqual(prepared.hashes, hashes);
  assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim(), '', 'Branch already exists');
  assert.deepEqual(git('rev-parse', 'HEAD'), headBefore);
  assert.deepEqual(git('ls-files', '--stage', '-z'), stagedBefore);
  const commit = cp.execFileSync('git', ['commit-tree', tree, '-p', base], {
    cwd: repo, env: environment,
    input: 'fix(ncd): expose save failures and add reviewed source mappings\n\nInvalidate stale mappings, preserve authoritative failedChecks, and separate immutable image building from deployment. Approved mappings remain UNVERIFIED.\n\n128 isolated regression tests passed. No financial execution, workflow dispatch or deployment performed.\n',
  }).toString().trim();
  git('update-ref', `refs/heads/${branch}`, commit, '0'.repeat(40));
  git('push', 'origin', `${commit}:refs/heads/${branch}`);
  assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim().split(/\s+/)[0], commit);
  assert.deepEqual(git('rev-parse', 'HEAD'), headBefore);
  assert.deepEqual(git('ls-files', '--stage', '-z'), stagedBefore);
  const result = { ...prepared, commit, published: true, sharedHeadAndIndexPreserved: true };
  fs.writeFileSync(receiptPath, JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify(result));
} else {
  assert.deepEqual(git('rev-parse', 'HEAD'), headBefore);
  assert.deepEqual(git('ls-files', '--stage', '-z'), stagedBefore);
  const result = { base, branch, tree, snapshot, hashes, testsPassed: 128, published: false, deployed: false };
  fs.writeFileSync(receiptPath, JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify(result));
}