const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const cp = require('node:child_process');
const assert = require('node:assert/strict');

const repo = path.resolve(__dirname, '..');
const environment = { ...process.env };
delete environment.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env: environment, maxBuffer: 64 * 1024 * 1024 });
const head = git('rev-parse', 'HEAD').toString().trim();
const base = git('ls-remote', 'origin', 'refs/heads/main').toString().trim().split(/\s+/)[0];
git('cat-file', '-e', base + '^{commit}');
const ancestor = git('merge-base', head, base).toString().trim();
const originalIndex = git('ls-files', '--stage', '-z');
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-application-candidate-'));
const files = [
  'services/ncd-portal/app.py',
  'services/ncd-portal/ncd_update_guard.py',
  'services/ncd-portal/_portal.js',
  'services/ncd-portal/_portal_runtime.js',
  'tests/test_ncd_single_instrument_isolation.py',
  'tests/test_ncd_rollback_api.py',
  'tests/test_ncd_portal_html.py',
];
const report = { base, head, ancestor, root, merged: [], conflicts: [], published: false, deployed: false };
for (const [position, file] of files.entries()) {
  const mainBytes = git('show', base + ':' + file);
  const local = fs.readFileSync(path.join(repo, file));
  const inputs = [mainBytes, git('show', ancestor + ':' + file), local];
  const inputPaths = inputs.map((bytes, index) => {
    const filename = path.join(root, `${position}-${index}.txt`);
    fs.writeFileSync(filename, bytes.toString('utf8').replace(/\r\n/g, '\n'));
    return filename;
  });
  const result = cp.spawnSync('git', ['merge-file', '-p', '-L', 'current-main', '-L', 'shared-head', '-L', 'local-ncd', ...inputPaths],
    { cwd: repo, env: environment, maxBuffer: 16 * 1024 * 1024 });
  assert(result.status !== null && result.status >= 0 && result.status < 128, `Merge failed for ${file}`);
  const target = path.join(root, 'candidate', file);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const text = result.stdout.toString('utf8');
  fs.writeFileSync(target, mainBytes.includes(Buffer.from('\r\n')) ? text.replace(/\n/g, '\r\n') : text);
  (result.status === 0 ? report.merged : report.conflicts).push(file);
  assert.deepEqual(fs.readFileSync(path.join(repo, file)), local, 'Concurrent local source change');
}
assert.equal(git('rev-parse', 'HEAD').toString().trim(), head);
assert.deepEqual(git('ls-files', '--stage', '-z'), originalIndex);
fs.writeFileSync(path.join(root, 'report.json'), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));