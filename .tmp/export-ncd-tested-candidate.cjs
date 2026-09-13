const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const cp = require('node:child_process');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');

const repo = path.resolve(__dirname, '..');
const base = 'f24194d218b21e6ce379511e10ccb47b2bcacd5d';
const snapshot = 'C:/Users/BryanMaiden/AppData/Local/Temp/ncd-application-candidate-j2Edyp/resolved-snapshot-85bIKW';
const files = [
  'services/ncd-portal/app.py', 'services/ncd-portal/ncd_update_guard.py',
  'services/ncd-portal/_portal.js', 'services/ncd-portal/_portal_runtime.js',
  'tests/test_ncd_single_instrument_isolation.py', 'tests/test_ncd_rollback_api.py',
  'tests/test_ncd_portal_html.py',
];
const environment = { ...process.env };
delete environment.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env: environment, maxBuffer: 64 * 1024 * 1024 });
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
const head = git('rev-parse', 'HEAD');
const index = git('ls-files', '--stage', '-z');
const before = files.map(file => hash(fs.readFileSync(path.join(snapshot, file))));
const patchPath = path.join(repo, 'Receipts/ncd-application-remediation-f24194d2.patch');
const reportPath = path.join(repo, 'Receipts/ncd-application-remediation-f24194d2.validation.json');
assert(!fs.existsSync(patchPath) && !fs.existsSync(reportPath), 'Release artifact already exists');
const test = cp.spawnSync('C:/Python313/python.exe', [path.join(repo, '.tmp/test-ncd-candidate-offline.py'), snapshot],
  { cwd: repo, env: environment, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024 });
process.stdout.write(test.stdout || '');
assert.equal(test.status, 0, 'Full candidate test run failed');
assert.deepEqual(files.map(file => hash(fs.readFileSync(path.join(snapshot, file)))), before, 'Candidate changed during verification');
const evidenceMatch = test.stdout.match(/ISOLATED_TEST_EVIDENCE=(.+)/);
assert(evidenceMatch, 'Test evidence path missing');
const junit = path.join(evidenceMatch[1].trim(), 'results.xml');
const summary = JSON.parse(cp.execFileSync('C:/Python313/python.exe', ['-c',
  'import json,sys,xml.etree.ElementTree as E; suites=E.parse(sys.argv[1]).getroot().findall("testsuite"); print(json.dumps({key:sum(int(s.attrib.get(key,0)) for s in suites) for key in ("tests","failures","errors","skipped")}))', junit], { encoding: 'utf8' }));
assert(summary.tests >= 126 && summary.failures === 0 && summary.errors === 0 && summary.skipped === 0);
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-release-artifact-'));
const entries = [];
for (const file of files) {
  const original = git('show', base + ':' + file);
  const originalText = original.toString('utf8');
  const normalized = fs.readFileSync(path.join(snapshot, file), 'utf8').replace(/\r\n/g, '\n');
  const crlfOnly = originalText.includes('\r\n') && !originalText.replace(/\r\n/g, '').includes('\n');
  const candidate = Buffer.from(crlfOnly ? normalized.replace(/\n/g, '\r\n') : normalized);
  for (const [side, bytes] of [['before', original], ['after', candidate]]) {
    const destination = path.join(root, side, file);
    fs.mkdirSync(path.dirname(destination), { recursive: true });
    fs.writeFileSync(destination, bytes);
  }
  entries.push({ path: file, baseSha256: hash(original), candidateSha256: hash(candidate), testedSha256: before[files.indexOf(file)] });
}
const diff = cp.spawnSync('git', ['-c', 'core.autocrlf=false', 'diff', '--no-index', '--binary', '--', 'before', 'after'],
  { cwd: root, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024 });
assert.equal(diff.status, 1, diff.stderr);
const patch = diff.stdout.replaceAll('a/before/', 'a/').replaceAll('b/after/', 'b/');
const temporaryPatch = path.join(root, 'candidate.patch');
fs.writeFileSync(temporaryPatch, patch);
cp.execFileSync('git', ['-c', 'core.autocrlf=false', 'apply', '--check', temporaryPatch], { cwd: path.join(root, 'before') });
cp.execFileSync('git', ['-c', 'core.autocrlf=false', 'apply', temporaryPatch], { cwd: path.join(root, 'before') });
for (const entry of entries) assert.equal(hash(fs.readFileSync(path.join(root, 'before', entry.path))), entry.candidateSha256);
assert.deepEqual(git('rev-parse', 'HEAD'), head);
assert.deepEqual(git('ls-files', '--stage', '-z'), index);
const remoteMain = git('ls-remote', 'origin', 'refs/heads/main').toString().trim().split(/\s+/)[0];
fs.writeFileSync(patchPath, patch);
fs.writeFileSync(reportPath, JSON.stringify({
  baseCommit: base, remoteMainAtVerification: remoteMain, baseIsCurrentMain: remoteMain === base,
  patch: path.relative(repo, patchPath).replaceAll('\\', '/'), patchSha256: hash(patch),
  tests: summary, junitSha256: hash(fs.readFileSync(junit)), files: entries,
  exactPatchApplicationVerified: true, sharedHeadAndIndexPreserved: true,
  published: false, deployed: false, providerVerificationComplete: false,
  limitation: 'Apply/reconcile against current main and rerun CI before publication. Node subprocesses are not OS-network-sandboxed.',
}, null, 2) + '\n');
console.log(JSON.stringify({ patchPath, reportPath, tests: summary, remoteMain, published: false, deployed: false }));