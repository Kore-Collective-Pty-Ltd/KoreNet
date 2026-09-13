const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const repo = path.resolve(__dirname, '..');
const env = { ...process.env };
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env, maxBuffer: 64 * 1024 * 1024 });
const baseline = '724ff630554bf7dd1711939f633e9892fe322ed0';
const base = git('rev-parse', 'origin/main').toString().trim();
const branch = 'fix/ncd-registry-evidence-availability';
const snapshot = 'C:/Users/BryanMaiden/AppData/Local/Temp/ncd-followup-bvgp5d/snapshot';
const files = ['services/ncd-portal/app.py', 'services/ncd-portal/_portal.js',
  'services/ncd-portal/_portal_runtime.js', 'tests/test_ncd_portal_html.py',
  'services/ncd-portal/SAVE_REMEDIATION.md'];
git('diff', '--quiet', baseline, base, '--', 'services/ncd-portal', 'services/shared',
  'korenet_infrastructure/persistence', 'tests/test_ncd_portal_html.py',
  'tests/test_ncd_rollback_api.py', 'tests/test_ncd_single_instrument_isolation.py', 'tests/test_ecosystem_control_center.py');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim(), '');
const entries = files.map(file => ({ path: file, sourceSha256: hash(fs.readFileSync(path.join(repo, file))),
  candidateSha256: hash(fs.readFileSync(path.join(snapshot, file))) }));
const state = { base, branch, newBranch: true, snapshot, entries, testsPassed: 171,
  commitMessage: 'fix(ncd): distinguish unavailable registry data from empty results\n\nValidate HTTP and response shape in registry and header refresh paths. Mark counters unavailable on failure instead of leaving stale or zero values. Keep successful empty responses as zero.\n\n171 isolated NCD/control-center tests passed. No certification state, governance, financial execution or deployment changed.\n' };
fs.writeFileSync(path.join(repo, '.tmp/ncd-registry-release.json'), JSON.stringify(state, null, 2) + '\n');
cp.execFileSync(process.execPath, [path.join(repo, '.tmp/publish-ncd-followup.cjs')], {
  cwd: repo, env: { ...env, NCD_PUBLICATION_STATE: path.join(repo, '.tmp/ncd-registry-release.json'),
    NCD_PUBLICATION_RECEIPT: path.join(repo, '.tmp/ncd-registry-publication.json') }, stdio: 'inherit' });