const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const cp = require('node:child_process');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const repo = path.resolve(__dirname, '..');
const env = {...process.env};
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, {cwd: repo, env, maxBuffer: 64 * 1024 * 1024});
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const publication = JSON.parse(fs.readFileSync(path.join(repo, '.tmp/ncd-save-publication.json')));
const head = git('rev-parse', 'HEAD').toString().trim();
const staged = git('ls-files', '--stage', '-z');
const files = ['services/ncd-portal/app.py', 'services/ncd-portal/ncd_update_guard.py',
  'services/ncd-portal/_portal.js', 'services/ncd-portal/_portal_runtime.js',
  'services/shared/ecosystem_control_center.py',
  'tests/test_ncd_single_instrument_isolation.py', 'tests/test_ncd_rollback_api.py',
  'tests/test_ncd_portal_html.py', 'tests/test_ecosystem_control_center.py'];
assert.equal(git('ls-remote', 'origin', `refs/heads/${publication.branch}`).toString().trim().split(/\s+/)[0], publication.commit);
const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-followup-'));
const snapshot = path.join(directory, 'snapshot');
fs.cpSync(publication.snapshot, snapshot, {recursive: true});
const entries = [];
for (const file of files) {
  const base = git('show', `${head}:${file}`);
  const upstream = git('show', `${publication.commit}:${file}`);
  const local = fs.readFileSync(path.join(repo, file));
  const normalize = bytes => bytes.toString('utf8').replace(/\r\n/g, '\n');
  const mergePaths = ['upstream', 'base', 'local'].map(name => path.join(directory, name));
  [upstream, base, local].forEach((bytes, index) => fs.writeFileSync(mergePaths[index], normalize(bytes)));
  const merge = cp.spawnSync('git', ['merge-file', '-p', ...mergePaths], {env, maxBuffer: 64 * 1024 * 1024});
  assert.equal(merge.status, 0, `Merge conflict in ${file}: ${merge.stderr}`);
  let content = merge.stdout.toString('utf8');
  if (upstream.includes(Buffer.from('\r\n'))) content = content.replace(/\n/g, '\r\n');
  const target = path.join(snapshot, file);
  fs.mkdirSync(path.dirname(target), {recursive: true});
  fs.writeFileSync(target, content);
  entries.push({path: file, sourceSha256: hash(local), candidateSha256: hash(fs.readFileSync(target))});
}
assert.equal(git('rev-parse', 'HEAD').toString().trim(), head);
assert.deepEqual(git('ls-files', '--stage', '-z'), staged);
const result = {base: publication.commit, branch: publication.branch, localHead: head, snapshot, entries};
fs.writeFileSync(path.join(repo, '.tmp/ncd-followup.json'), JSON.stringify(result, null, 2) + '\n');
console.log(JSON.stringify(result, null, 2));