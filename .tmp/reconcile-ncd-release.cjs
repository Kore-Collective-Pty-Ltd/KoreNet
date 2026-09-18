const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const cp = require('node:child_process');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');

const repo = path.resolve(__dirname, '..');
const base = 'beab65de6a35782ce8c67a4437794513f0e1f936';
const receipt = JSON.parse(fs.readFileSync(path.join(repo, 'Receipts/ncd-application-remediation-f24194d2.validation.json'), 'utf8'));
const patch = fs.readFileSync(path.join(repo, receipt.patch));
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
assert.equal(hash(patch), receipt.patchSha256);
const environment = { ...process.env };
delete environment.GIT_INDEX_FILE;
delete environment.PYTHONPATH;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env: environment, maxBuffer: 64 * 1024 * 1024 });
const head = git('rev-parse', 'HEAD');
const index = git('ls-files', '--stage', '-z');
assert.equal(git('ls-remote', 'origin', 'refs/heads/main').toString().trim().split(/\s+/)[0], base);
const sources = ['services/ncd-portal', 'services/shared', 'korenet_infrastructure', ...receipt.files.filter(file => file.path.startsWith('tests/')).map(file => file.path)];
assert.equal(git('diff', '--name-only', receipt.baseCommit, base, '--', ...sources).toString(), '');
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-reconciled-main-'));
const snapshot = path.join(root, 'snapshot');
fs.mkdirSync(snapshot);
const archive = path.join(root, 'source.zip');
git('archive', '--format=zip', '--output=' + archive, base, '--', ...sources);
cp.execFileSync('tar', ['-xf', archive, '-C', snapshot]);
const patchFile = path.join(repo, receipt.patch);
cp.execFileSync('git', ['-c', 'core.autocrlf=false', 'apply', '--check', patchFile], { cwd: snapshot });
cp.execFileSync('git', ['-c', 'core.autocrlf=false', 'apply', patchFile], { cwd: snapshot });
for (const file of receipt.files) assert.equal(hash(fs.readFileSync(path.join(snapshot, file.path))), file.candidateSha256, file.path);
const test = cp.spawnSync('C:/Python313/python.exe', [path.join(repo, '.tmp/test-ncd-candidate-offline.py'), snapshot],
  { cwd: repo, env: environment, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024 });
process.stdout.write(test.stdout || '');
assert.equal(test.status, 0, 'Candidate verification failed');
const evidence = test.stdout.match(/ISOLATED_TEST_EVIDENCE=(.+)/);
assert(evidence);
const junit = path.join(evidence[1].trim(), 'results.xml');
const tests = JSON.parse(cp.execFileSync('C:/Python313/python.exe', ['-c',
  'import json,sys,xml.etree.ElementTree as E; suites=E.parse(sys.argv[1]).getroot().findall("testsuite"); print(json.dumps({key:sum(int(s.attrib.get(key,0)) for s in suites) for key in ("tests","failures","errors","skipped")}))', junit], { encoding: 'utf8' }));
assert.equal(tests.tests, 126);
assert.equal(tests.failures + tests.errors + tests.skipped, 0);
for (const file of receipt.files) assert.equal(hash(fs.readFileSync(path.join(snapshot, file.path))), file.candidateSha256, 'Tests altered candidate: ' + file.path);
assert.deepEqual(git('rev-parse', 'HEAD'), head);
assert.deepEqual(git('ls-files', '--stage', '-z'), index);
const currentMain = git('ls-remote', 'origin', 'refs/heads/main').toString().trim().split(/\s+/)[0];
const reportPath = path.join(repo, 'Receipts/ncd-application-remediation-beab65de.validation.json');
assert(!fs.existsSync(reportPath), 'Validation receipt already exists');
fs.writeFileSync(reportPath, JSON.stringify({
  baseCommit: base, priorBaseCommit: receipt.baseCommit, snapshot,
  patch: receipt.patch, patchSha256: receipt.patchSha256,
  tests, junitSha256: hash(fs.readFileSync(junit)), files: receipt.files,
  sourceAndTestedDependenciesUnchanged: true, exactPatchApplicationVerified: true,
  sharedHeadAndIndexPreserved: true, currentMainAtCompletion: currentMain,
  baseIsCurrentMain: currentMain === base, published: false, deployed: false,
  providerVerificationComplete: false,
  releaseWarning: 'Main workflow combines build and deployment. Do not dispatch as build-only. Provider integration and readiness remain incomplete.',
}, null, 2) + '\n');
console.log(JSON.stringify({reportPath, snapshot, tests, currentMain, published:false, deployed:false}));